from datetime import datetime, time

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.http import HttpResponseRedirect
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from appointments.models import Appointment
from chatbot.api import available_times, department_available_times
from departments.models import Department
from doctors.models import Doctor
from insurance.forms import PatientInsuranceForm
from insurance.models import AppointmentInsurance, InsuranceProvider, PatientInsurance
from patients.models import Patient
from .forms import EmployeeRegistrationForm, PatientRegistrationForm, PortalLoginForm
from .models import EmployeeProfile, Notification, PatientProfile


def portal_register(request):
    if request.user.is_authenticated:
        return redirect('portal-dashboard')
    patient_form = PatientRegistrationForm(prefix='patient')
    employee_form = EmployeeRegistrationForm(prefix='employee')
    if request.method == 'POST':
        account_type = request.POST.get('account_type', 'patient')
        if account_type == 'employee':
            employee_form = EmployeeRegistrationForm(request.POST, prefix='employee')
            if employee_form.is_valid():
                employee_form.save()
                messages.success(request, 'Your employee registration is awaiting administrator approval. You can sign in after it is approved.')
                return redirect('portal-login')
        else:
            patient_form = PatientRegistrationForm(request.POST, request.FILES, prefix='patient')
            if patient_form.is_valid():
                user = patient_form.save()
                login(request, user, backend='django.contrib.auth.backends.ModelBackend')
                return redirect('patient-dashboard')
    return render(request, 'portal/register.html', {
        'patient_form': patient_form, 'employee_form': employee_form,
        'active_tab': request.POST.get('account_type', 'patient'),
    })


class PortalLoginView(LoginView):
    template_name = 'portal/login.html'
    authentication_form = PortalLoginForm
    redirect_authenticated_user = True

    def get_success_url(self):
        return self.get_redirect_url() or reverse('portal-dashboard')


@login_required
def portal_dashboard(request):
    if request.user.is_staff:
        return redirect('/admin/')
    if hasattr(request.user, 'patient_profile'):
        return redirect('patient-dashboard')
    employee = getattr(request.user, 'employee_profile', None)
    if employee and employee.is_approved and request.user.is_active:
        return redirect('staff-dashboard')
    messages.error(request, 'This account does not have an active portal profile. Contact the hospital administrator.')
    return redirect('portal-login')


def _patient_profile(user):
    profile = getattr(user, 'patient_profile', None)
    if not profile:
        raise PermissionDenied('A patient portal account is required.')
    return profile


@login_required
def patient_dashboard(request):
    profile = _patient_profile(request.user)
    appointments = Appointment.objects.filter(patient=profile.patient).select_related('doctor', 'department', 'insurance_selection__provider')
    upcoming = appointments.filter(scheduled_for__gte=timezone.now()).exclude(status__in=(Appointment.Status.CANCELLED, Appointment.Status.COMPLETED))
    history = appointments.filter(scheduled_for__lt=timezone.now()) | appointments.filter(status__in=(Appointment.Status.CANCELLED, Appointment.Status.COMPLETED))
    notifications = Notification.objects.filter(user=request.user)[:6]
    insurance = PatientInsurance.objects.filter(patient=profile.patient).select_related('provider').first()
    insured_appointments = appointments.filter(
        insurance_selection__isnull=False,
    ).select_related('insurance_selection__provider')[:8]
    insurance_form = PatientInsuranceForm(instance=insurance or PatientInsurance(patient=profile.patient))
    return render(request, 'portal/patient_dashboard.html', {
        'profile': profile, 'upcoming': upcoming[:6], 'history': history[:6],
        'appointment_count': appointments.count(), 'pending_count': appointments.filter(status=Appointment.Status.REQUESTED).count(),
        'notifications': notifications, 'insurance': insurance, 'insurance_form': insurance_form,
        'insured_appointments': insured_appointments,
    })


@login_required
def appointment_tracking(request):
    profile = _patient_profile(request.user)
    appointments = Appointment.objects.filter(patient=profile.patient).select_related('doctor', 'department', 'insurance_selection__provider')
    reference = request.GET.get('reference', '').strip().upper()
    selected = appointments.filter(reference__iexact=reference).first() if reference else None
    return render(request, 'portal/tracking.html', {
        'appointments': appointments, 'reference': reference, 'selected': selected,
        'not_found': bool(reference and not selected),
    })


@login_required
def appointment_create(request):
    profile = getattr(request.user, 'patient_profile', None)
    if profile is None:
        if request.user.is_staff:
            return redirect('/admin/')
        messages.error(
            request,
            'Appointment booking requires a patient account. Sign in with a patient account or create one to book a visit.',
        )
        return redirect('portal-dashboard')
    departments = Department.objects.filter(is_active=True)
    doctors = Doctor.objects.filter(is_active=True, department__is_active=True).select_related('department')
    providers = InsuranceProvider.objects.filter(is_active=True)
    patient_insurance = PatientInsurance.objects.filter(patient=profile.patient).first()
    error = None
    if request.method == 'POST':
        try:
            department = departments.get(pk=request.POST.get('department'))
            doctor_id = request.POST.get('doctor') or None
            doctor = doctors.get(pk=doctor_id, department=department) if doctor_id else None
            provider_id = request.POST.get('insurance_provider') or None
            provider = providers.get(pk=provider_id) if provider_id else None
            if provider and (not patient_insurance or not patient_insurance.has_insurance):
                raise ValueError('Add insurance details to your patient profile before using insurance for an appointment.')
            if provider and patient_insurance and patient_insurance.verification_status == PatientInsurance.VerificationStatus.REJECTED:
                raise ValueError('Your insurance details need updating before they can be used. Please review the insurance section on your dashboard.')
            visit_date = datetime.strptime(request.POST.get('preferred_date', ''), '%Y-%m-%d').date()
            visit_time = time.fromisoformat(request.POST.get('preferred_time', ''))
            reason = request.POST.get('reason', '').strip()[:240]
            if visit_date < timezone.localdate() or visit_date.weekday() not in settings.CHAT_BOOKING_WEEKDAYS:
                raise ValueError('Choose an available future weekday.')
            if visit_time.strftime('%H:%M') not in (available_times(doctor, visit_date) if doctor else department_available_times(department, visit_date)):
                raise ValueError('That appointment time is no longer available. Choose another time.')
            scheduled_for = timezone.make_aware(datetime.combine(visit_date, visit_time), timezone.get_current_timezone())
            with transaction.atomic():
                appointment = Appointment.objects.create(
                    patient=profile.patient, department=department, doctor=doctor,
                    scheduled_for=scheduled_for, reason=reason,
                )
                if provider:
                    AppointmentInsurance.objects.create(appointment=appointment, provider=provider)
            messages.success(request, f'Appointment request {appointment.reference} received. The hospital team will contact you to confirm it.')
            return redirect('appointment-tracking')
        except (Department.DoesNotExist, Doctor.DoesNotExist, InsuranceProvider.DoesNotExist, ValueError) as exc:
            error = str(exc) or 'Enter valid appointment details.'
    return render(request, 'portal/appointment_form.html', {
        'departments': departments, 'doctors': doctors, 'error': error,
        'providers': providers, 'patient_insurance': patient_insurance,
    })


@login_required
@require_POST
def appointment_manage(request, reference):
    profile = _patient_profile(request.user)
    appointment = get_object_or_404(
        Appointment.objects.select_related('department', 'doctor'),
        reference__iexact=reference, patient=profile.patient,
    )
    action = request.POST.get('action')
    if appointment.status in (Appointment.Status.COMPLETED, Appointment.Status.CANCELLED):
        messages.error(request, 'This appointment can no longer be changed.')
        return redirect('appointment-tracking')
    if action == 'cancel':
        appointment.status = Appointment.Status.CANCELLED
        appointment.save(update_fields=['status'])
        messages.success(request, f'Appointment {appointment.reference} cancelled.')
        return redirect('appointment-tracking')
    if action == 'reschedule':
        try:
            visit_date = datetime.strptime(request.POST.get('preferred_date', ''), '%Y-%m-%d').date()
            visit_time = time.fromisoformat(request.POST.get('preferred_time', ''))
            if visit_date < timezone.localdate() or visit_date.weekday() not in settings.CHAT_BOOKING_WEEKDAYS:
                raise ValueError('Choose an available future weekday.')
            with transaction.atomic():
                appointment = Appointment.objects.select_for_update().select_related('doctor', 'department').get(pk=appointment.pk)
                if visit_date < timezone.localdate() or visit_date.weekday() not in settings.CHAT_BOOKING_WEEKDAYS:
                    raise ValueError('Choose an available future weekday.')
                appointment.status = Appointment.Status.CANCELLED
                appointment.save(update_fields=['status'])
                slots = available_times(appointment.doctor, visit_date) if appointment.doctor else department_available_times(appointment.department, visit_date)
                if visit_time.strftime('%H:%M') not in slots:
                    raise ValueError('That time is not available. Choose another time.')
                appointment.scheduled_for = timezone.make_aware(datetime.combine(visit_date, visit_time), timezone.get_current_timezone())
                appointment.status = Appointment.Status.RESCHEDULED
                appointment.save(update_fields=['scheduled_for', 'status'])
            messages.success(request, f'Appointment {appointment.reference} rescheduled. The hospital team will confirm the new time.')
        except ValueError as exc:
            messages.error(request, str(exc) or 'Enter a valid date and time.')
        return redirect(f'{reverse("appointment-tracking")}?reference={appointment.reference}')
    messages.error(request, 'Choose a valid appointment action.')
    return redirect('appointment-tracking')


@login_required
def staff_dashboard(request):
    if request.user.is_superuser:
        return redirect('/admin/')
    profile = getattr(request.user, 'employee_profile', None)
    if not profile or not profile.is_approved or not request.user.is_active:
        raise PermissionDenied
    appointments = Appointment.objects.select_related('patient', 'doctor', 'department')
    if profile.role == EmployeeProfile.Role.DOCTOR:
        appointments = appointments.filter(doctor=profile.doctor) if profile.doctor_id else appointments.none()
    elif profile.role in (EmployeeProfile.Role.NURSE, EmployeeProfile.Role.LAB_TECHNICIAN, EmployeeProfile.Role.PHARMACIST):
        appointments = appointments.filter(department=profile.department)
    if profile.role not in (EmployeeProfile.Role.ADMINISTRATOR, EmployeeProfile.Role.RECEPTIONIST):
        appointments = appointments.filter(scheduled_for__gte=timezone.now())
    return render(request, 'portal/staff_dashboard.html', {
        'profile': profile, 'appointments': appointments[:50], 'can_manage': profile.role in (
            EmployeeProfile.Role.ADMINISTRATOR, EmployeeProfile.Role.RECEPTIONIST,
        ), 'status_choices': Appointment.Status.choices,
        'doctor_choices': Doctor.objects.filter(is_active=True, department__is_active=True).select_related('department'),
    })


@login_required
@require_POST
def staff_appointment_update(request, reference):
    profile = getattr(request.user, 'employee_profile', None)
    if not profile or not profile.is_approved or not request.user.is_active:
        raise PermissionDenied
    if profile.role not in (EmployeeProfile.Role.ADMINISTRATOR, EmployeeProfile.Role.RECEPTIONIST):
        raise PermissionDenied
    appointment = get_object_or_404(Appointment, reference__iexact=reference)
    new_status = request.POST.get('status')
    allowed = {value for value, _label in Appointment.Status.choices}
    if new_status not in allowed:
        messages.error(request, 'Choose a valid appointment status.')
    else:
        preferred_date = request.POST.get('preferred_date', '').strip()
        preferred_time = request.POST.get('preferred_time', '').strip()
        doctor_id = request.POST.get('doctor', '').strip()
        try:
            if bool(preferred_date) != bool(preferred_time):
                raise ValueError('Enter both a new appointment date and time.')
            with transaction.atomic():
                appointment = Appointment.objects.select_for_update().select_related('department', 'doctor').get(pk=appointment.pk)
                doctor = appointment.doctor
                if doctor_id:
                    doctor = Doctor.objects.get(pk=doctor_id, is_active=True, department=appointment.department)
                elif 'doctor' in request.POST:
                    doctor = None
                if preferred_date:
                    visit_date = datetime.strptime(preferred_date, '%Y-%m-%d').date()
                    visit_time = time.fromisoformat(preferred_time)
                    if not appointment.department_id:
                        raise ValueError('Assign a department before changing the appointment time.')
                    if visit_date < timezone.localdate() or visit_date.weekday() not in settings.CHAT_BOOKING_WEEKDAYS:
                        raise ValueError('Choose an available future weekday.')
                    appointment.status = Appointment.Status.CANCELLED
                    appointment.save(update_fields=['status'])
                    slots = available_times(doctor, visit_date) if doctor else department_available_times(appointment.department, visit_date)
                    if visit_time.strftime('%H:%M') not in slots:
                        raise ValueError('That time is not available. Choose another time.')
                    appointment.scheduled_for = timezone.make_aware(datetime.combine(visit_date, visit_time), timezone.get_current_timezone())
                    appointment.doctor = doctor
                    appointment.status = Appointment.Status.RESCHEDULED
                    appointment.save(update_fields=['scheduled_for', 'doctor', 'status'])
                elif doctor_id or 'doctor' in request.POST:
                    appointment.doctor = doctor
                    appointment.save(update_fields=['doctor'])
                if not preferred_date:
                    appointment.status = new_status
                    appointment.save(update_fields=['status'])
            messages.success(request, f'Appointment {appointment.reference} updated.')
        except (ValueError, Doctor.DoesNotExist) as exc:
            messages.error(request, str(exc) or 'Choose a valid doctor, date, and time.')
    return redirect('staff-dashboard')


@login_required
@require_POST
def notification_read(request, notification_id):
    notification = get_object_or_404(Notification, pk=notification_id, user=request.user)
    notification.is_read = True
    notification.save(update_fields=['is_read'])
    next_url = request.POST.get('next', '')
    if not url_has_allowed_host_and_scheme(
        next_url, allowed_hosts={request.get_host()}, require_https=request.is_secure(),
    ):
        next_url = reverse('patient-dashboard')
    return HttpResponseRedirect(next_url)
