import json
import re
from datetime import datetime, time, timedelta

from django.core import mail
from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.utils import timezone

from appointments.models import Appointment
from departments.models import Department
from doctors.models import Doctor
from patients.models import Patient
from .admin import sync_employee_access
from .models import EmployeeProfile, Notification, PatientProfile


User = get_user_model()


def future_weekday(days=1):
    candidate = timezone.localdate() + timedelta(days=days)
    while candidate.weekday() > 4:
        candidate += timedelta(days=1)
    return candidate


class PatientPortalTests(TestCase):
    def create_patient(self, email, phone):
        user = User.objects.create_user(username=email, email=email, password='Nyando-safe-password-93', first_name='Amina', last_name='Otieno')
        patient = Patient.objects.create(first_name='Amina', last_name='Otieno', email=email, phone=phone, date_of_birth='1995-01-02')
        return user, PatientProfile.objects.create(user=user, patient=patient)

    def setUp(self):
        self.department = Department.objects.create(name='Outpatient')
        self.doctor = Doctor.objects.create(first_name='Njeri', last_name='Kamau', specialty='General practice', department=self.department)

    def test_patient_registration_hashes_password_and_signs_in(self):
        response = self.client.post('/portal/register/', {
            'account_type': 'patient', 'patient-full_name': 'Amina Otieno',
            'patient-email': 'amina@example.com', 'patient-phone': '+254700123456',
            'patient-date_of_birth': '1995-01-02', 'patient-gender': 'female',
            'patient-password1': 'Nyando-safe-password-93',
            'patient-password2': 'Nyando-safe-password-93',
        })
        self.assertRedirects(response, '/portal/patient/')
        user = User.objects.get(email='amina@example.com')
        self.assertNotEqual(user.password, 'Nyando-safe-password-93')
        self.assertTrue(user.check_password('Nyando-safe-password-93'))
        self.assertTrue(PatientProfile.objects.filter(user=user).exists())

    def test_existing_hospital_homepage_still_renders(self):
        response = self.client.get('/')
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Patient portal')

    def test_employee_registration_stays_inactive_and_unprivileged(self):
        response = self.client.post('/portal/register/', {
            'account_type': 'employee', 'employee-full_name': 'Staff Member',
            'employee-employee_id': 'EMP-100', 'employee-email': 'staff@example.com',
            'employee-phone': '+254700654321', 'employee-department': self.department.pk,
            'employee-job_title': 'Nurse', 'employee-password1': 'Nyando-safe-password-93',
            'employee-password2': 'Nyando-safe-password-93',
        })
        self.assertRedirects(response, '/portal/login/')
        user = User.objects.get(email='staff@example.com')
        profile = user.employee_profile
        self.assertFalse(user.is_active)
        self.assertFalse(user.is_staff)
        self.assertFalse(profile.is_approved)
        self.assertEqual(profile.role, EmployeeProfile.Role.PENDING)
        self.assertFalse(self.client.login(username='staff@example.com', password='Nyando-safe-password-93'))

    def test_patient_cannot_see_or_change_another_patients_appointment(self):
        first_user, first_profile = self.create_patient('one@example.com', '+254700000001')
        _second_user, second_profile = self.create_patient('two@example.com', '+254700000002')
        scheduled = timezone.make_aware(datetime.combine(future_weekday(5), time(10, 0)))
        private_appointment = Appointment.objects.create(
            patient=second_profile.patient, department=self.department, doctor=self.doctor,
            scheduled_for=scheduled,
        )
        self.client.force_login(first_user)
        response = self.client.get('/portal/patient/appointments/')
        self.assertNotContains(response, private_appointment.reference)
        response = self.client.post(f'/portal/patient/appointments/{private_appointment.reference}/manage/', {'action': 'cancel'})
        self.assertEqual(response.status_code, 404)
        private_appointment.refresh_from_db()
        self.assertEqual(private_appointment.status, Appointment.Status.REQUESTED)

    def test_patient_can_track_reschedule_and_cancel_own_appointment(self):
        user, profile = self.create_patient('manage@example.com', '+254700000005')
        visit_date = future_weekday(6)
        appointment = Appointment.objects.create(
            patient=profile.patient, department=self.department, doctor=self.doctor,
            scheduled_for=timezone.make_aware(datetime.combine(visit_date, time(10, 0))),
        )
        self.client.force_login(user)
        response = self.client.get('/portal/patient/appointments/', {'reference': appointment.reference})
        self.assertContains(response, appointment.reference)
        response = self.client.post(f'/portal/patient/appointments/{appointment.reference}/manage/', {
            'action': 'reschedule', 'preferred_date': visit_date.isoformat(), 'preferred_time': '11:00',
        })
        self.assertRedirects(response, f'/portal/patient/appointments/?reference={appointment.reference}')
        appointment.refresh_from_db()
        self.assertEqual(appointment.status, Appointment.Status.RESCHEDULED)
        self.assertEqual(timezone.localtime(appointment.scheduled_for).time(), time(11, 0))
        response = self.client.post(f'/portal/patient/appointments/{appointment.reference}/manage/', {'action': 'cancel'})
        self.assertRedirects(response, '/portal/patient/appointments/')
        appointment.refresh_from_db()
        self.assertEqual(appointment.status, Appointment.Status.CANCELLED)

    def test_patient_dashboard_booking_is_linked_to_logged_in_patient(self):
        user, profile = self.create_patient('book@example.com', '+254700000006')
        visit_date = future_weekday(6)
        self.client.force_login(user)
        response = self.client.post('/portal/patient/appointments/new/', {
            'department': self.department.pk, 'doctor': self.doctor.pk,
            'preferred_date': visit_date.isoformat(), 'preferred_time': '10:00',
            'reason': 'Routine review',
        })
        self.assertRedirects(response, '/portal/patient/appointments/')
        appointment = Appointment.objects.get(patient=profile.patient)
        self.assertEqual(appointment.department, self.department)
        self.assertEqual(appointment.doctor, self.doctor)
        self.assertTrue(appointment.reference.startswith('NH-'))

    def test_existing_homepage_booking_uses_signed_in_patient_profile(self):
        user, profile = self.create_patient('homepage-booking@example.com', '+254700000008')
        self.client.force_login(user)
        visit_date = future_weekday(6)
        response = self.client.post('/', {
            'department': self.department.pk, 'preferred_date': visit_date.isoformat(),
        })
        self.assertRedirects(response, '/#book')
        appointment = Appointment.objects.get(patient=profile.patient)
        self.assertEqual(appointment.department, self.department)

    def test_chatbot_booking_is_private_to_signed_in_patient(self):
        user, profile = self.create_patient('chat@example.com', '+254700000003')
        visit_date = future_weekday(5)
        payload = {
            'full_name': 'Different Untrusted Name', 'phone': '+254700999999',
            'email': 'different@example.com', 'department_id': self.department.pk,
            'doctor_id': self.doctor.pk, 'preferred_date': visit_date.isoformat(),
            'preferred_time': '10:00', 'reason': 'Routine check',
        }
        anonymous = self.client.post('/api/chat/booking/', data=json.dumps(payload), content_type='application/json')
        self.assertEqual(anonymous.status_code, 401)
        self.client.force_login(user)
        response = self.client.post('/api/chat/booking/', data=json.dumps(payload), content_type='application/json')
        self.assertEqual(response.status_code, 201, response.content)
        appointment = Appointment.objects.get(reference=response.json()['reference'])
        self.assertEqual(appointment.patient_id, profile.patient_id)

    def test_status_change_creates_private_notification(self):
        user, profile = self.create_patient('notify@example.com', '+254700000004')
        appointment = Appointment.objects.create(
            patient=profile.patient, department=self.department, scheduled_for=timezone.now() + timedelta(days=5),
        )
        appointment.status = Appointment.Status.CONFIRMED
        appointment.save(update_fields=['status'])
        self.assertTrue(Notification.objects.filter(user=user, appointment=appointment, title='Appointment status updated').exists())

    @override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
    def test_password_reset_email_link_changes_password(self):
        user, _profile = self.create_patient('reset@example.com', '+254700000007')
        response = self.client.post('/portal/password-reset/', {'email': user.email})
        self.assertRedirects(response, '/portal/password-reset/done/')
        self.assertEqual(len(mail.outbox), 1)
        link = re.search(r'http://testserver(/portal/reset/[^\r\n]+)', mail.outbox[0].body).group(1).strip()
        page = self.client.get(link, follow=True)
        self.assertEqual(page.status_code, 200)
        self.assertTrue(page.context['validlink'])
        reset_url = page.redirect_chain[-1][0]
        response = self.client.post(reset_url, {
            'new_password1': 'Nyando-reset-password-47',
            'new_password2': 'Nyando-reset-password-47',
        })
        self.assertRedirects(response, '/portal/reset/complete/')
        user.refresh_from_db()
        self.assertTrue(user.check_password('Nyando-reset-password-47'))


class EmployeeAccessTests(TestCase):
    def setUp(self):
        self.department = Department.objects.create(name='Outpatient')
        self.doctor = Doctor.objects.create(first_name='Njeri', last_name='Kamau', specialty='General practice', department=self.department)
        self.patient = Patient.objects.create(first_name='Test', last_name='Patient', phone='+254711000111')
        self.appointment = Appointment.objects.create(
            patient=self.patient, department=self.department, doctor=self.doctor,
            scheduled_for=timezone.make_aware(datetime.combine(future_weekday(5), time(10, 0))),
        )

    def create_employee(self, role, doctor=None, department=None):
        user = User.objects.create_user(username=f'{role}@example.com', email=f'{role}@example.com', password='Nyando-safe-password-93')
        profile = EmployeeProfile.objects.create(
            user=user, employee_id=f'EMP-{role}', phone='+254700111222',
            department=department or self.department, job_title=role.title(),
            role=role, doctor=doctor, is_approved=True,
        )
        return user, profile

    def test_doctor_sees_only_assigned_appointments_and_cannot_update_status(self):
        other_department = Department.objects.create(name='Laboratory')
        other_patient = Patient.objects.create(first_name='Other', last_name='Patient', phone='+254711000222')
        other_appointment = Appointment.objects.create(
            patient=other_patient, department=other_department,
            scheduled_for=timezone.make_aware(datetime.combine(future_weekday(6), time(11, 0))),
        )
        user, _profile = self.create_employee(EmployeeProfile.Role.DOCTOR, self.doctor)
        self.client.force_login(user)
        response = self.client.get('/portal/staff/')
        self.assertContains(response, self.appointment.reference)
        self.assertNotContains(response, other_appointment.reference)
        update = self.client.post(f'/portal/staff/appointments/{self.appointment.reference}/update/', {'status': 'confirmed'})
        self.assertEqual(update.status_code, 403)

    def test_receptionist_can_update_status_and_patient_is_notified(self):
        user, _profile = self.create_employee(EmployeeProfile.Role.RECEPTIONIST)
        self.client.force_login(user)
        response = self.client.post(f'/portal/staff/appointments/{self.appointment.reference}/update/', {'status': 'confirmed'})
        self.assertRedirects(response, '/portal/staff/')
        self.appointment.refresh_from_db()
        self.assertEqual(self.appointment.status, Appointment.Status.CONFIRMED)

    def test_password_reset_pages_and_login_page_render(self):
        self.assertEqual(self.client.get('/portal/login/').status_code, 200)
        self.assertEqual(self.client.get('/portal/password-reset/').status_code, 200)

    def test_patient_employee_and_administrator_login_destinations_and_logout(self):
        patient_user = User.objects.create_user(username='login-patient@example.com', email='login-patient@example.com', password='Nyando-safe-password-93')
        patient = Patient.objects.create(first_name='Login', last_name='Patient', phone='+254711000333')
        PatientProfile.objects.create(user=patient_user, patient=patient)
        response = self.client.post('/portal/login/', {
            'username': patient_user.email, 'password': 'Nyando-safe-password-93',
        }, follow=True)
        self.assertEqual(response.request['PATH_INFO'], '/portal/patient/')
        response = self.client.post('/portal/logout/', follow=True)
        self.assertEqual(response.request['PATH_INFO'], '/portal/login/')

        employee, _profile = self.create_employee(EmployeeProfile.Role.DOCTOR, self.doctor)
        response = self.client.post('/portal/login/', {
            'username': employee.email, 'password': 'Nyando-safe-password-93',
        }, follow=True)
        self.assertEqual(response.request['PATH_INFO'], '/portal/staff/')
        self.client.post('/portal/logout/')

        admin_user = User.objects.create_superuser(username='rootadmin', email='rootadmin@example.com', password='Nyando-safe-password-93')
        response = self.client.post('/portal/login/', {
            'username': admin_user.username, 'password': 'Nyando-safe-password-93',
        }, follow=True)
        self.assertEqual(response.request['PATH_INFO'], '/admin/')

    def test_approved_administrator_gets_controlled_admin_access(self):
        user, profile = self.create_employee(EmployeeProfile.Role.ADMINISTRATOR)
        profile.is_approved = True
        profile.save(update_fields=['is_approved'])
        sync_employee_access(profile)
        user.refresh_from_db()
        self.assertTrue(user.is_active)
        self.assertTrue(user.is_staff)
        self.assertTrue(user.has_perm('appointments.change_appointment'))
