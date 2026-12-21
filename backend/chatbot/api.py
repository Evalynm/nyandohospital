import json
import re
import urllib.error
import urllib.request
from datetime import date, datetime, time, timedelta

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import transaction
from django.db.models import Q
from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_GET, require_POST

from appointments.models import Appointment
from accounts.models import PatientProfile
from departments.models import Department
from doctors.models import Doctor
from services.models import Service
from insurance.models import AppointmentInsurance, InsuranceProvider, PatientInsurance
from pages.models import CareerOpportunity, SiteContact

try:
    from rest_framework import serializers
    from rest_framework.decorators import api_view as drf_api_view
    from rest_framework.decorators import throttle_classes
    from rest_framework.response import Response as DRFResponse
    from rest_framework.throttling import AnonRateThrottle
    DRF_AVAILABLE = True
except ImportError:
    DRF_AVAILABLE = False
    serializers = None
    throttle_classes = lambda classes: (lambda view: view)
    AnonRateThrottle = None


if DRF_AVAILABLE:
    class ChatMessageInput(serializers.Serializer):
        message = serializers.CharField(max_length=1000, trim_whitespace=True)

    class ChatBookingInput(serializers.Serializer):
        full_name = serializers.CharField(max_length=160, trim_whitespace=True)
        phone = serializers.CharField(max_length=30, trim_whitespace=True)
        email = serializers.EmailField(required=False, allow_blank=True)
        department_id = serializers.IntegerField(min_value=1)
        doctor_id = serializers.IntegerField(min_value=1, required=False, allow_null=True)
        insurance_provider_id = serializers.IntegerField(min_value=1, required=False, allow_null=True)
        preferred_date = serializers.DateField()
        preferred_time = serializers.TimeField(format='%H:%M')
        reason = serializers.CharField(max_length=240, required=False, allow_blank=True, trim_whitespace=True)


SLOT_MINUTES = int(getattr(settings, 'CHAT_SLOT_MINUTES', 30))
CLINIC_START = time.fromisoformat(getattr(settings, 'CHAT_CLINIC_START', '08:30'))
CLINIC_CLOSE = time.fromisoformat(getattr(settings, 'CHAT_CLINIC_CLOSE', '18:30'))
BOOKING_WEEKDAYS = set(getattr(settings, 'CHAT_BOOKING_WEEKDAYS', (0, 1, 2, 3, 4)))
ACTIVE_BOOKING_STATUSES = [Appointment.Status.REQUESTED, Appointment.Status.CONFIRMED, Appointment.Status.RESCHEDULED]


def api_view(methods):
    return drf_api_view(methods) if DRF_AVAILABLE else (require_POST if methods == ['POST'] else require_GET)


def response(data, status=200):
    return DRFResponse(data, status=status) if DRF_AVAILABLE else JsonResponse(data, status=status)


def request_data(request):
    if DRF_AVAILABLE:
        return request.data
    try:
        return json.loads(request.body.decode('utf-8') or '{}')
    except (UnicodeDecodeError, json.JSONDecodeError):
        return {}


def validate_payload(serializer_class, data):
    if not DRF_AVAILABLE:
        return data, None
    serializer = serializer_class(data=data)
    if serializer.is_valid():
        return serializer.validated_data, None
    return None, serializer.errors


def hospital_knowledge():
    services = list(
        Service.objects.filter(is_available=True, is_proposed=False)
        .select_related('department').values('name', 'description', 'details', 'fee_kes', 'department__name')
    )
    departments = list(Department.objects.filter(is_active=True).values('name', 'description'))
    doctors = list(
        Doctor.objects.filter(is_active=True, department__is_active=True)
        .select_related('department').values(
            'first_name', 'last_name', 'specialty', 'qualifications', 'availability', 'bio', 'department__name',
        )
    )
    contact = SiteContact.objects.filter(pk=1).first()
    insurance_providers = list(InsuranceProvider.objects.filter(is_active=True).values_list('name', flat=True))
    opportunities = list(
        CareerOpportunity.objects.filter(is_published=True)
        .values('title', 'opportunity_type', 'department', 'location', 'summary', 'application_deadline')
    )
    for opportunity in opportunities:
        if opportunity['application_deadline']:
            opportunity['application_deadline'] = opportunity['application_deadline'].isoformat()
    days = ('Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday')
    weekdays = ', '.join(days[day] for day in sorted(BOOKING_WEEKDAYS))
    start_label = CLINIC_START.strftime('%I:%M %p').lstrip('0').lower()
    close_label = CLINIC_CLOSE.strftime('%I:%M %p').lstrip('0').lower()
    last_start = (datetime.combine(date.today(), CLINIC_CLOSE) - timedelta(minutes=SLOT_MINUTES)).strftime('%I:%M %p').lstrip('0').lower()
    service_facts = []
    for service in services:
        fact = {'name': service['name'], 'description': service['description'], 'details': service['details']}
        if service['department__name']:
            fact['department'] = service['department__name']
        if service['fee_kes'] is not None:
            fact['fee_kes'] = str(service['fee_kes'])
        service_facts.append(fact)
    doctor_facts = [
        {
            'name': f"Dr. {doctor['first_name']} {doctor['last_name']}",
            'specialty': doctor['specialty'], 'department': doctor['department__name'],
            'qualifications': doctor['qualifications'], 'availability': doctor['availability'],
            'bio': doctor['bio'],
        }
        for doctor in doctors
    ]
    return {
        'hospital': 'Nyando Hospital',
        'location': 'Nyando, Kenya. A street address has not been provided.',
        'contact': {
            'phone': contact.phone if contact else '',
            'email': contact.email if contact else '',
        },
        'appointment_booking': 'Patients can sign in to the patient portal to request appointments and track updates. A request is not confirmed until the hospital team approves or contacts the patient.',
        'appointment_hours': f'Appointments are offered {weekdays}, from {start_label} through {last_start}, in {SLOT_MINUTES}-minute slots. The hospital closes at {close_label}.',
        'departments': departments,
        'services': service_facts,
        'doctors': doctor_facts,
        'accepted_insurance_providers': insurance_providers,
        'insurance_guidance': 'Patients can add insurance details in their patient account. Insurance verification is handled by authorized hospital employees. Appointment insurance selection is saved with that appointment.',
        'published_careers': opportunities,
        'patient_portal': 'Patient registration and login are available from the website. Patients can manage insurance details, request and track appointments, and see appointment notifications in their dashboard.',
    }


def local_answer(message, knowledge):
    normalized = message.casefold()
    if any(word in normalized for word in ('hour', 'open', 'close', 'time are you')):
        return f'Appointment booking hours are {knowledge["appointment_hours"]} These are appointment slots and do not confirm all hospital service opening hours.'
    if any(word in normalized for word in ('where', 'location', 'address', 'find you')):
        return f'Nyando Hospital is in {knowledge["location"]}'
    if any(word in normalized for word in ('phone', 'call', 'email', 'contact')):
        contact = knowledge['contact']
        return f"You can contact Nyando Hospital by phone at {contact['phone']} or email at {contact['email']}." if contact['phone'] and contact['email'] else 'The hospital contact details are not configured right now. Please use the contact page on the website.'
    if any(word in normalized for word in ('doctor', 'specialist', 'clinician')):
        if not knowledge['doctors']:
            return 'There are no active doctor profiles listed right now. Please contact the hospital team for current clinician information.'
        names = '; '.join(f'{d["name"]} — {d["specialty"]}, {d["department"]}. Availability: {d["availability"]}' for d in knowledge['doctors'])
        return f'The active clinicians listed by Nyando Hospital are: {names}.'
    if 'department' in normalized:
        departments = '; '.join(f"{item['name']}: {item['description']}" if item['description'] else item['name'] for item in knowledge['departments'])
        return 'The active departments listed are: ' + (departments or 'No departments are currently listed.')
    if any(word in normalized for word in ('service', 'services', 'treatment', 'care')):
        services = '; '.join(f"{item['name']}: {item['description']}" if item['description'] else item['name'] for item in knowledge['services'])
        return 'Nyando Hospital currently lists these available services: ' + (services or 'Please contact the hospital for current service information.')
    if any(word in normalized for word in ('insurance', 'insurer', 'provider', 'cover')):
        providers = ', '.join(knowledge['accepted_insurance_providers']) or 'No insurance providers are currently listed as accepted.'
        return f"Accepted insurance providers are: {providers}. {knowledge['insurance_guidance']}"
    if any(word in normalized for word in ('appointment', 'book', 'booking', 'visit')):
        return f"{knowledge['appointment_booking']} {knowledge['appointment_hours']}"
    if any(word in normalized for word in ('account', 'dashboard', 'sign in', 'login', 'register')):
        return knowledge['patient_portal']
    if any(word in normalized for word in ('career', 'job', 'vacancy', 'internship')):
        roles = knowledge['published_careers']
        return 'Published opportunities: ' + '; '.join(f"{role['title']} ({role['location']})" for role in roles) if roles else 'There are no published career opportunities right now. Please check the Careers page later.'
    return 'I can help with Nyando Hospital services, departments, clinicians, contact details, accepted insurance providers, patient accounts, career opportunities, and appointment requests. What would you like to know?'


def call_openai(message, knowledge):
    api_key = getattr(settings, 'OPENAI_API_KEY', '').strip()
    if not api_key:
        return None
    instructions = (
        'You are Nyando Hospital’s website assistant. Be warm, concise, and careful. '
        'Answer hospital questions only from the verified hospital facts supplied below. '
        'Never invent clinicians, services, prices, policies, contact details, addresses, or availability. '
        'If a fact is absent, say it has not been confirmed. For general health questions, provide brief general education only; do not diagnose or prescribe. '
        'For urgent or life-threatening symptoms, advise going to the nearest emergency department or contacting local emergency services now. '
        'Use all relevant supplied hospital facts, including service descriptions, departments, clinicians, contact information, insurance providers, published careers, and appointment guidance. '
        'Do not solicit patient identifiers in a normal conversation. Booking details are handled separately and are never sent in this API request. '
        'Verified facts: ' + json.dumps(knowledge, ensure_ascii=False)
    )
    payload = json.dumps({
        'model': getattr(settings, 'OPENAI_MODEL', 'gpt-6.3-astra'),
        'store': False,
        'instructions': instructions,
        'input': message,
        'max_output_tokens': 350,
    }).encode('utf-8')
    req = urllib.request.Request(
        'https://api.openai.com/v1/responses', data=payload, method='POST',
        headers={'Authorization': f'Bearer {api_key}', 'Content-Type': 'application/json'},
    )
    with urllib.request.urlopen(req, timeout=18) as result:
        result_data = json.loads(result.read().decode('utf-8'))
    output = result_data.get('output_text', '').strip()
    if output:
        return output
    chunks = []
    for item in result_data.get('output', []):
        if item.get('type') == 'message':
            chunks.extend(part.get('text', '') for part in item.get('content', []) if part.get('type') == 'output_text')
    return '\n'.join(chunks).strip() or 'I could not prepare a response just now. Please try again.'


@csrf_protect
@api_view(['POST'])
@throttle_classes([AnonRateThrottle] if DRF_AVAILABLE else [])
def chat_message(request):
    data, errors = validate_payload(ChatMessageInput if DRF_AVAILABLE else None, request_data(request))
    message = str((data or {}).get('message', '')).strip()
    if errors or not message or len(message) > 1000:
        return response({'error': 'Please enter a message under 1,000 characters.'}, 400)
    knowledge = hospital_knowledge()
    try:
        answer = call_openai(message, knowledge)
        if answer is None:
            answer = local_answer(message, knowledge)
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, KeyError, ValueError):
        answer = 'I could not reach the AI assistant right now. Please try again in a moment.'
    return response({'reply': answer})


@api_view(['GET'])
@throttle_classes([AnonRateThrottle] if DRF_AVAILABLE else [])
def booking_options(request):
    departments = list(Department.objects.filter(is_active=True).values('id', 'name'))
    doctors = list(
        Doctor.objects.filter(is_active=True, department__is_active=True)
        .select_related('department').values('id', 'first_name', 'last_name', 'specialty', 'department_id')
    )
    for doctor in doctors:
        doctor['name'] = f"Dr. {doctor.pop('first_name')} {doctor.pop('last_name')}"
    insurance_providers = []
    if request.user.is_authenticated:
        patient_profile = PatientProfile.objects.filter(user=request.user).select_related('patient').first()
        coverage = PatientInsurance.objects.filter(patient=patient_profile.patient, has_insurance=True).first() if patient_profile else None
        if coverage and coverage.verification_status != PatientInsurance.VerificationStatus.REJECTED:
            insurance_providers = list(InsuranceProvider.objects.filter(is_active=True).values('id', 'name'))
    return response({'departments': departments, 'doctors': doctors, 'insurance_providers': insurance_providers})


def available_times(doctor, visit_date):
    if visit_date < timezone.localdate() or visit_date.weekday() not in BOOKING_WEEKDAYS:
        return []
    current = datetime.combine(visit_date, CLINIC_START)
    closing = datetime.combine(visit_date, CLINIC_CLOSE)
    times = []
    while current + timedelta(minutes=SLOT_MINUTES) <= closing:
        slot = timezone.make_aware(current, timezone.get_current_timezone())
        is_taken = Appointment.objects.filter(
            scheduled_for=slot, status__in=ACTIVE_BOOKING_STATUSES,
        ).filter(Q(doctor=doctor) | Q(doctor__isnull=True, department_id=doctor.department_id)).exists()
        if slot > timezone.localtime() and not is_taken:
            times.append(current.strftime('%H:%M'))
        current += timedelta(minutes=SLOT_MINUTES)
    return times


def department_available_times(department, visit_date):
    clinicians = list(Doctor.objects.filter(
        department=department, is_active=True,
    ))
    if clinicians:
        open_times = set()
        for clinician in clinicians:
            open_times.update(available_times(clinician, visit_date))
        return sorted(open_times)
    if visit_date < timezone.localdate() or visit_date.weekday() not in BOOKING_WEEKDAYS:
        return []
    current = datetime.combine(visit_date, CLINIC_START)
    closing = datetime.combine(visit_date, CLINIC_CLOSE)
    times = []
    while current + timedelta(minutes=SLOT_MINUTES) <= closing:
        slot = timezone.make_aware(current, timezone.get_current_timezone())
        occupied = Appointment.objects.filter(
            department=department, scheduled_for=slot, status__in=ACTIVE_BOOKING_STATUSES,
        ).exists()
        if slot > timezone.localtime() and not occupied:
            times.append(current.strftime('%H:%M'))
        current += timedelta(minutes=SLOT_MINUTES)
    return times


@api_view(['GET'])
@throttle_classes([AnonRateThrottle] if DRF_AVAILABLE else [])
def booking_availability(request):
    doctor_id = request.query_params.get('doctor_id') if DRF_AVAILABLE else request.GET.get('doctor_id')
    department_id = request.query_params.get('department_id') if DRF_AVAILABLE else request.GET.get('department_id')
    date_value = request.query_params.get('date') if DRF_AVAILABLE else request.GET.get('date')
    try:
        visit_date = date.fromisoformat(date_value or '')
        department = Department.objects.get(pk=int(department_id), is_active=True)
        doctor = None
        if doctor_id:
            doctor = Doctor.objects.select_related('department').get(
                pk=int(doctor_id), is_active=True, department=department,
            )
    except (ValueError, TypeError, Department.DoesNotExist, Doctor.DoesNotExist):
        return response({'error': 'Choose a valid clinician and appointment date.'}, 400)
    return response({
        'date': visit_date.isoformat(),
        'times': available_times(doctor, visit_date) if doctor else department_available_times(department, visit_date),
        'time_zone': 'Africa/Nairobi',
        'slot_minutes': SLOT_MINUTES,
    })


def validate_booking_payload(data):
    if DRF_AVAILABLE:
        serializer = ChatBookingInput(data=data)
        if serializer.is_valid():
            return serializer.validated_data, None
        return None, serializer.errors
    cleaned = dict(data)
    required = ('full_name', 'phone', 'department_id', 'preferred_date', 'preferred_time')
    if any(not str(cleaned.get(field, '')).strip() for field in required):
        return None, {'error': 'Please complete all required appointment details.'}
    try:
        cleaned['department_id'] = int(cleaned['department_id'])
        cleaned['doctor_id'] = int(cleaned['doctor_id']) if cleaned.get('doctor_id') else None
        cleaned['insurance_provider_id'] = int(cleaned['insurance_provider_id']) if cleaned.get('insurance_provider_id') else None
        cleaned['preferred_date'] = date.fromisoformat(str(cleaned['preferred_date']))
        cleaned['preferred_time'] = time.fromisoformat(str(cleaned['preferred_time']))
    except (ValueError, TypeError):
        return None, {'error': 'Please choose a valid date and time.'}
    cleaned['full_name'] = str(cleaned['full_name']).strip()
    cleaned['phone'] = str(cleaned['phone']).strip()
    cleaned['email'] = str(cleaned.get('email', '')).strip()
    cleaned['reason'] = str(cleaned.get('reason', '')).strip()
    if len(cleaned['full_name']) < 3 or not re.fullmatch(r'[+\d][\d\s()\-]{6,29}', cleaned['phone']):
        return None, {'error': 'Enter a full name and a valid phone number.'}
    if len(cleaned['reason']) > 240:
        return None, {'error': 'The appointment reason must be 240 characters or fewer.'}
    if cleaned['email']:
        try:
            validate_email(cleaned['email'])
        except ValidationError:
            return None, {'error': 'Enter a valid email address or leave it blank.'}
    return cleaned, None


@csrf_protect
@api_view(['POST'])
@throttle_classes([AnonRateThrottle] if DRF_AVAILABLE else [])
def create_chat_booking(request):
    if not request.user.is_authenticated:
        return response({'error': 'Sign in to your patient account before booking.'}, 401)
    patient_profile = PatientProfile.objects.select_related('patient').filter(user=request.user).first()
    if not patient_profile:
        return response({'error': 'A patient portal account is required to book through chat.'}, 403)
    data, errors = validate_booking_payload(request_data(request))
    if errors or not data:
        return response({'error': errors or 'Please complete all required appointment details.'}, 400)
    full_name = str(data['full_name']).strip()
    phone = str(data['phone']).strip()
    email = str(data.get('email', '')).strip()
    reason = str(data.get('reason', '')).strip()[:240]
    visit_date = data['preferred_date']
    preferred_time = data['preferred_time']
    if len(full_name) < 3 or not re.fullmatch(r'[+\d][\d\s()\-]{6,29}', phone):
        return response({'error': 'Enter a full name and a valid phone number.'}, 400)
    if visit_date < timezone.localdate() or visit_date.weekday() not in BOOKING_WEEKDAYS:
        return response({'error': 'Choose a future weekday for your appointment.'}, 400)
    if preferred_time.minute not in (0, 30) or preferred_time.second or preferred_time < CLINIC_START or preferred_time >= CLINIC_CLOSE:
        return response({'error': 'Choose a 30-minute appointment slot between 8:30 a.m. and 6:00 p.m.'}, 400)
    if email:
        try:
            validate_email(email)
        except ValidationError:
            return response({'error': 'Enter a valid email address or leave it blank.'}, 400)
    try:
        department = Department.objects.get(pk=data['department_id'], is_active=True)
        doctor = Doctor.objects.get(pk=data['doctor_id'], department=department, is_active=True) if data.get('doctor_id') else None
        insurance_provider = None
        if data.get('insurance_provider_id'):
            coverage = PatientInsurance.objects.filter(patient=patient_profile.patient, has_insurance=True).first()
            if not coverage or coverage.verification_status == PatientInsurance.VerificationStatus.REJECTED:
                return response({'error': 'Update your insurance details in the patient dashboard before using insurance.'}, 400)
            insurance_provider = InsuranceProvider.objects.get(pk=data['insurance_provider_id'], is_active=True)
    except (Department.DoesNotExist, Doctor.DoesNotExist):
        return response({'error': 'That department or clinician is no longer available. Please refresh the options.'}, 400)
    except InsuranceProvider.DoesNotExist:
        return response({'error': 'That insurance provider is not currently accepted.'}, 400)

    scheduled_for = timezone.make_aware(datetime.combine(visit_date, preferred_time), timezone.get_current_timezone())
    try:
        with transaction.atomic():
            department = Department.objects.select_for_update().get(pk=department.pk, is_active=True)
            if doctor:
                doctor = Doctor.objects.select_for_update().get(pk=doctor.pk, is_active=True)
                conflict = Appointment.objects.filter(
                    scheduled_for=scheduled_for, status__in=ACTIVE_BOOKING_STATUSES,
                ).filter(Q(doctor=doctor) | Q(doctor__isnull=True, department=department)).exists()
            else:
                clinician_ids = Doctor.objects.filter(department=department, is_active=True).values_list('pk', flat=True)
                if clinician_ids.exists():
                    conflict = not any(
                        not Appointment.objects.filter(scheduled_for=scheduled_for, status__in=ACTIVE_BOOKING_STATUSES)
                        .filter(Q(doctor_id=clinician_id) | Q(doctor__isnull=True, department=department)).exists()
                        for clinician_id in clinician_ids
                    )
                else:
                    conflict = Appointment.objects.filter(
                        scheduled_for=scheduled_for, department=department,
                        status__in=ACTIVE_BOOKING_STATUSES,
                    ).exists()
            if conflict:
                return response({'error': 'That time was just booked. Please choose another available time.'}, 409)
            patient = patient_profile.patient
            appointment = Appointment.objects.create(
                patient=patient, department=department, doctor=doctor,
                scheduled_for=scheduled_for, reason=reason,
                status=Appointment.Status.REQUESTED,
            )
            if insurance_provider:
                AppointmentInsurance.objects.create(appointment=appointment, provider=insurance_provider)
    except (Doctor.DoesNotExist, Department.DoesNotExist):
        return response({'error': 'That clinician is no longer available. Please refresh the options.'}, 409)

    local_time = timezone.localtime(appointment.scheduled_for).strftime('%A, %d %B %Y at %I:%M %p')
    provider = str(doctor) if doctor else f'the {department.name} team'
    insurance_note = f' using {insurance_provider.name}' if insurance_provider else ''
    return response({
        'message': f'Your appointment request {appointment.reference} is received for {local_time} with {provider}{insurance_note}. The hospital team will contact you to confirm it.',
        'appointment_id': appointment.pk,
        'reference': appointment.reference,
        'status': appointment.get_status_display(),
    }, 201)
