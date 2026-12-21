from django.http import JsonResponse
from django.db.models import Q
from django.contrib import messages
from django.shortcuts import redirect
from django.shortcuts import render
from django.shortcuts import get_object_or_404
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.utils import timezone
from django.contrib.auth.decorators import login_required
from django.db import transaction
from datetime import datetime, time
from appointments.models import Appointment
from departments.models import Department
from doctors.models import Doctor
from patients.models import Patient
from services.models import Service
from insurance.models import AppointmentInsurance, InsuranceProvider, PatientInsurance
from .models import CareerOpportunity, NewsletterSubscription
from .forms import DentalAppointmentForm, MaternityAppointmentForm, NewsletterSignupForm


def newsletter_subscribe(request):
    if request.method != 'POST':
        return redirect('home')
    form = NewsletterSignupForm(request.POST)
    next_url = request.POST.get('next', '')
    if form.is_valid():
        NewsletterSubscription.objects.update_or_create(
            email=form.cleaned_data['email'].strip().lower(),
            defaults={'is_active': True},
        )
        messages.success(request, 'You are subscribed to Nyando Hospital updates.', extra_tags='newsletter')
    else:
        for errors in form.errors.values():
            for error in errors:
                messages.error(request, error, extra_tags='newsletter')
    if not url_has_allowed_host_and_scheme(
        next_url, allowed_hosts={request.get_host()}, require_https=request.is_secure(),
    ):
        next_url = reverse('home')
    return redirect(next_url)


def home(request):
    departments = Department.objects.filter(is_active=True)
    patient_profile = getattr(request.user, 'patient_profile', None) if request.user.is_authenticated else None
    patient_insurance = PatientInsurance.objects.filter(patient=patient_profile.patient).first() if patient_profile else None
    if request.method == 'POST':
        if patient_profile:
            full_name = f'{patient_profile.patient.first_name} {patient_profile.patient.last_name}'.strip()
            phone = patient_profile.patient.phone
        else:
            full_name = request.POST.get('full_name', '').strip()
            phone = request.POST.get('phone', '').strip()
        department_id = request.POST.get('department', '').strip()
        preferred_date = request.POST.get('preferred_date', '').strip()

        if not full_name or not phone or not department_id or not preferred_date:
            messages.error(request, 'Please enter your name and phone number, choose a department, and select a preferred date.')
        else:
            try:
                visit_date = datetime.strptime(preferred_date, '%Y-%m-%d').date()
                if visit_date < timezone.localdate():
                    raise ValueError('The preferred date must be today or later.')
                department = departments.filter(pk=department_id).first() if department_id else None
                if department_id and department is None:
                    raise ValueError('Please select a valid department.')

                if patient_profile:
                    patient = patient_profile.patient
                else:
                    name_parts = full_name.split(maxsplit=1)
                    patient = Patient.objects.create(
                        first_name=name_parts[0],
                        last_name=name_parts[1] if len(name_parts) > 1 else name_parts[0],
                        phone=phone,
                    )
                scheduled_for = timezone.make_aware(datetime.combine(visit_date, time(9, 0)))
                provider_id = request.POST.get('insurance_provider', '').strip()
                provider = None
                if provider_id:
                    if not patient_insurance or not patient_insurance.has_insurance or patient_insurance.verification_status == PatientInsurance.VerificationStatus.REJECTED:
                        raise ValueError('Update your insurance details in the patient dashboard before using insurance.')
                    provider = InsuranceProvider.objects.filter(pk=provider_id, is_active=True).first()
                    if not provider:
                        raise ValueError('Select an accepted insurance provider.')
                with transaction.atomic():
                    appointment = Appointment.objects.create(
                        patient=patient,
                        department=department,
                        scheduled_for=scheduled_for,
                        status=Appointment.Status.REQUESTED,
                    )
                    if provider:
                        AppointmentInsurance.objects.create(appointment=appointment, provider=provider)
                messages.success(request, f'Appointment request {appointment.reference} has been received. Our team will contact you to confirm the visit.')
                return redirect('/#book')
            except ValueError as error:
                messages.error(request, str(error) or 'Please enter a valid preferred date.')

    active_services = Service.objects.filter(is_available=True, is_proposed=False).select_related('department')
    active_doctors = Doctor.objects.filter(is_active=True, department__is_active=True)
    context = {
        'departments': departments,
        'doctors': active_doctors.select_related('department')[:8],
        'services': active_services,
        'featured_services': active_services[:6],
        'proposed_services': Service.objects.filter(is_available=True, is_proposed=True).select_related('department'),
        'about_clinician_count': active_doctors.count(),
        'about_service_count': active_services.count(),
        'patient_insurance': patient_insurance,
        'accepted_insurance_providers': InsuranceProvider.objects.filter(is_active=True),
    }
    return render(request, 'index.html', context)


def health_check(request):
    return JsonResponse({'status': 'ok', 'service': 'Nyando Hospital'})


def dental_care(request):
    patient_profile = getattr(request.user, 'patient_profile', None) if request.user.is_authenticated else None
    patient = patient_profile.patient if patient_profile else None
    form = DentalAppointmentForm(request.POST or None, patient=patient)
    if request.method == 'POST':
        if not patient_profile:
            return redirect(f"/portal/login/?next={request.path}#dental-appointment")
        if form.is_valid():
            data = form.cleaned_data
            scheduled_for = timezone.make_aware(
                datetime.combine(data['preferred_date'], data['preferred_time']), timezone.get_current_timezone()
            )
            try:
                with transaction.atomic():
                    dentist = data['dentist']
                    if dentist:
                        Doctor.objects.select_for_update().get(pk=dentist.pk)
                        booked = Appointment.objects.filter(doctor=dentist, scheduled_for=scheduled_for).exclude(
                            status__in=(Appointment.Status.CANCELLED, Appointment.Status.COMPLETED)
                        ).exists()
                        if booked:
                            form.add_error('preferred_time', 'That dentist was just booked. Please choose another time.')
                            raise ValueError('time_unavailable')
                    patient.first_name, _, patient.last_name = data['full_name'].partition(' ')
                    patient.last_name = patient.last_name or patient.first_name
                    patient.phone, patient.email = data['phone'], data['email']
                    patient.save(update_fields=['first_name', 'last_name', 'phone', 'email'])
                    dental_service = Service.objects.filter(slug='dental-services', is_available=True).first()
                    department = dental_service.department if dental_service else Department.objects.filter(name__icontains='dental', is_active=True).first()
                    appointment = Appointment.objects.create(
                        patient=patient, doctor=dentist, department=department,
                        service=dental_service, scheduled_for=scheduled_for,
                        reason=(data['service_name'] + (': ' + data['additional_information'] if data['additional_information'] else ''))[:240],
                    )
                    if data.get('insurance_provider'):
                        AppointmentInsurance.objects.create(appointment=appointment, provider=data['insurance_provider'])
                messages.success(request, f'Dental appointment request {appointment.reference} has been received. Your care team will contact you to confirm it.')
                return redirect('dental-care')
            except ValueError:
                pass
    dental_history = Appointment.objects.filter(patient=patient, service__slug='dental-services').select_related('doctor', 'service') if patient else []
    dentists = Doctor.objects.filter(is_active=True).filter(
        Q(specialty__icontains='dent') | Q(department__name__icontains='dent')
    ).select_related('department')
    return render(request, 'dental_care.html', {
        'form': form, 'patient_profile': patient_profile, 'dentists': dentists,
        'dental_history': dental_history,
    })


def mother_baby_care(request):
    patient_profile = getattr(request.user, 'patient_profile', None) if request.user.is_authenticated else None
    form = MaternityAppointmentForm(request.POST or None, patient=patient_profile.patient if patient_profile else None)
    if request.method == 'POST':
        if not request.user.is_authenticated:
            return redirect(f'/portal/login/?next={request.path}#appointment')
        if not patient_profile:
            messages.error(request, 'A registered patient account is required to request and track an appointment.')
            return redirect('mother-baby-care')
        if form.is_valid():
            data = form.cleaned_data
            department = Department.objects.filter(is_active=True, name__icontains='maternity').first()
            if not department:
                department = Department.objects.filter(is_active=True, name__icontains='maternal').first()
            if not department:
                department = Department.objects.filter(is_active=True, name__icontains='reproductive').first()
            with transaction.atomic():
                appointment = Appointment.objects.create(
                    patient=patient_profile.patient,
                    doctor=data['doctor'],
                    department=department,
                    scheduled_for=timezone.make_aware(datetime.combine(data['preferred_date'], time(9, 0))),
                    reason=data['additional_information'],
                    is_maternity=True,
                    mother_full_name=data['mother_full_name'],
                    mother_phone=data['mother_phone'],
                    mother_email=data['mother_email'],
                    mother_date_of_birth=data['mother_date_of_birth'],
                    pregnancy_trimester=data['pregnancy_trimester'],
                    expected_delivery_date=data['expected_delivery_date'],
                )
                if data.get('insurance_provider'):
                    AppointmentInsurance.objects.create(appointment=appointment, provider=data['insurance_provider'])
            messages.success(request, f'Maternity appointment request {appointment.reference} received. The care team will contact you to confirm your visit.')
            return redirect(f'/portal/patient/appointments/?reference={appointment.reference}')
    return render(request, 'mother_baby_care.html', {
        'form': form,
        'doctors': form.fields['doctor'].queryset,
        'patient_profile': patient_profile,
    })


def content_page(request, page):
    page_data = {
        'about': {
            'title': 'About Nyando Hospital',
            'intro': 'Compassionate healthcare, close to home.',
            'description': 'We are here to support individuals and families with attentive care and clear guidance. Our team can help you find the right service and plan your next step.',
        },
        'services': {
            'title': 'Medical Services',
            'intro': 'Explore care for you and your family.',
            'description': 'Browse the services available at Nyando Hospital. Contact our team if you have questions about a service or need help planning a visit.',
        },
        'doctors': {
            'title': 'Our Doctors',
            'intro': 'Meet the clinical team supporting our community.',
            'description': 'Learn about our clinicians and their specialties. Contact us to find the right clinician for your needs.',
        },
        'community': {
            'title': 'Our Community',
            'intro': 'Care is built around people and community.',
            'description': 'Healthcare starts with listening. Explore moments and stories connected to community care in Kenya.',
        },
        'contact': {
            'title': 'Contact Nyando Hospital',
            'intro': 'We are ready to help you plan your visit.',
            'description': 'Reach our team by phone or email, or send an appointment request online. We will help you with the next steps.',
        },
        'careers': {
            'title': 'Careers at Nyando Hospital',
            'intro': 'Build your future while caring for our community.',
            'description': 'Explore employment, internship, and student attachment opportunities with our team. Contact us to ask about current openings and placement availability.',
        },
    }
    context = {'page': page, **page_data[page]}
    if page == 'services':
        context['services'] = Service.objects.filter(
            is_available=True, is_proposed=False
        ).select_related('department')
        context['proposed_services'] = Service.objects.filter(
            is_available=True, is_proposed=True
        )
    elif page == 'doctors':
        context['doctors'] = Doctor.objects.filter(is_active=True).select_related('department')
    elif page == 'community':
        context['gallery'] = [
            ('images/community-outreach-clinic.jpg', 'Healthcare team at a community clinic', 'Community health outreach', 'Listening and providing care close to home'),
            ('images/operating-room-care.jpg', 'Clinician working in an operating room', 'Care in the operating room', 'Clinical teams supporting patient care'),
            ('images/pharmacy-team.jpg', 'Healthcare worker in a pharmacy', 'Pharmacy care', 'Helping patients with their medicines'),
            ('images/clinician-profile.jpg', 'Clinician in a white coat', 'Our healthcare professionals', 'People dedicated to caring for others'),
            ('images/healthcare-advocacy.jpg', 'Healthcare worker at an advocacy event in Kenya', 'Healthcare advocacy in Kenya', 'This image is from a wider healthcare story, not a Nyando Hospital event.'),
        ]
    elif page == 'contact':
        context['departments'] = Department.objects.filter(is_active=True)
    elif page == 'careers':
        published_opportunities = CareerOpportunity.objects.filter(is_published=True)
        context['opportunities'] = published_opportunities.filter(
            Q(application_deadline__isnull=True) |
            Q(application_deadline__gte=timezone.localdate())
        )
    return render(request, 'content_page.html', context)


def service_detail(request, service_slug):
    service = get_object_or_404(Service, slug=service_slug, is_available=True)
    image_catalog = {
        'outpatient-services': [
            ('images/outpatient-consultation.jpg', 'A doctor consulting a patient'),
            ('images/outpatient-follow-up.jpg', 'Doctor and patient discussing follow-up care'),
            ('images/outpatient-checkup.jpg', 'A clinician checking a patient’s blood pressure'),
        ],
        'emergency-services': [
            ('images/emergency-response-team.jpg', 'Emergency team transporting a patient'),
            ('images/emergency-outreach-care.jpg', 'A healthcare worker providing emergency support'),
            ('images/ambulance-care.jpg', 'A paramedic caring for a patient in an ambulance'),
        ],
        'maternity-and-reproductive-health': [
            ('images/community-outreach-clinic.jpg', 'Healthcare team at a community clinic'),
            ('images/clinician-profile.jpg', 'Healthcare professional'),
        ],
        'pediatric-services': [
            ('images/pediatric-imaging-care.jpg', 'Child receiving a reassuring visit from a clinician'),
            ('images/pediatric-well-baby.jpg', 'Pediatrician examining a baby during a well-baby visit'),
            ('images/pediatric-checkup.jpg', 'Pediatrician checking a young patient with a stethoscope'),
        ],
        'pharmacy-services': [
            ('images/pharmacy-team.jpg', 'Healthcare worker in a pharmacy'),
        ],
        'surgical-services': [
            ('images/operating-room-care.jpg', 'Clinician working in an operating room'),
        ],
        'inpatient-services': [
            ('images/services-patient-room.jpg', 'Hospital patient room'),
        ],
        'radiology-and-imaging': [
            ('images/outpatient-checkup.jpg', 'A patient receiving a clinical checkup'),
        ],
        'optician-services': [
            ('images/optician-equipment.jpg', 'Optometrist performing an eye examination'),
            ('images/optician-vision-test.jpg', 'Patient checking vision through prescription glasses'),
            ('images/optician-glasses-fitting.jpg', 'Optician helping a patient try on eyeglasses'),
        ],
    }
    context = {
        'service': service,
        'service_items': [line.strip() for line in service.details.splitlines() if line.strip()],
        'service_images': image_catalog.get(service.slug, [
            ('images/community-health-outreach.jpg', 'Healthcare team supporting the community'),
        ]),
        'related_services': Service.objects.filter(
            is_available=True, is_proposed=service.is_proposed
        ).exclude(pk=service.pk).order_by('sort_order')[:4],
    }
    return render(request, 'service_detail.html', context)
