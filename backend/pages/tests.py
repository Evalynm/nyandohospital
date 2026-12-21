from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone

from appointments.models import Appointment
from departments.models import Department
from doctors.models import Doctor
from patients.models import Patient
from accounts.models import PatientProfile
from services.models import Service


class DentalCareTests(TestCase):
    def setUp(self):
        self.department = Department.objects.create(name='Dental Care')
        self.service = Service.objects.get(name='Dental Services')
        self.service.department = self.department
        self.service.is_available = True
        self.service.save(update_fields=['department', 'is_available'])
        self.dentist = Doctor.objects.create(
            first_name='Asha', last_name='Odhiambo', specialty='Dentist',
            qualifications='BDS', department=self.department,
        )
        self.user = get_user_model().objects.create_user(
            username='patient@example.com', email='patient@example.com', password='test-password-123',
        )
        self.patient = Patient.objects.create(
            first_name='Mina', last_name='Otieno', phone='+254700111222', email='patient@example.com',
        )
        PatientProfile.objects.create(user=self.user, patient=self.patient)
        self.client.force_login(self.user)
        self.date = timezone.localdate() + timedelta(days=1)

    def appointment_data(self, **overrides):
        data = {
            'full_name': 'Mina Otieno', 'phone': '+254700111222', 'email': 'patient@example.com',
            'service_name': 'General Dental Checkups', 'dentist': str(self.dentist.pk),
            'preferred_date': self.date.isoformat(), 'preferred_time': '14:00',
            'additional_information': 'Routine visit',
        }
        data.update(overrides)
        return data

    def test_dental_page_shows_for_guests_and_lists_services(self):
        self.client.logout()
        response = self.client.get('/dental-care/')
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Your Smile Deserves the Best Dental Care.')
        self.assertContains(response, 'Braces and Orthodontics')

    def test_patient_can_book_and_see_dental_request(self):
        response = self.client.post('/dental-care/', self.appointment_data())
        self.assertRedirects(response, '/dental-care/')
        appointment = Appointment.objects.get(patient=self.patient)
        self.assertEqual(appointment.status, Appointment.Status.REQUESTED)
        self.assertEqual(appointment.service, self.service)
        self.assertEqual(appointment.doctor, self.dentist)
        self.assertContains(self.client.get('/dental-care/'), 'Your dental appointment history')

    def test_dentist_cannot_be_booked_twice_at_same_time(self):
        self.client.post('/dental-care/', self.appointment_data())
        response = self.client.post('/dental-care/', self.appointment_data())
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Appointment.objects.filter(doctor=self.dentist).count(), 1)
        self.assertContains(response, 'already has an appointment')

    def test_booking_requires_patient_portal_login(self):
        self.client.logout()
        response = self.client.post('/dental-care/', self.appointment_data())
        self.assertRedirects(response, '/portal/login/?next=/dental-care/#dental-appointment')
        self.assertEqual(Appointment.objects.count(), 0)


class RouteAndPatientIsolationTests(TestCase):
    def test_admin_routes_require_staff_access(self):
        response = self.client.get('/admin/')
        self.assertEqual(response.status_code, 302)
        self.assertIn('/admin/login/', response.url)
        user = get_user_model().objects.create_user(username='patient', password='safe-password-123')
        self.client.force_login(user)
        response = self.client.get('/admin/')
        self.assertEqual(response.status_code, 302)
        self.assertIn('/admin/login/', response.url)

    def test_public_booking_does_not_attach_to_existing_patient_by_phone(self):
        department = Department.objects.get(name='General Medicine')
        owner = Patient.objects.create(first_name='Own', last_name='Record', phone='+254700777111')
        user = get_user_model().objects.create_user(username='record-owner', password='safe-password-123')
        PatientProfile.objects.create(user=user, patient=owner)
        response = self.client.post('/', {
            'full_name': 'Different Person', 'phone': owner.phone,
            'department': department.pk,
            'preferred_date': (timezone.localdate() + timedelta(days=2)).isoformat(),
        })
        self.assertRedirects(response, '/#book')
        appointment = Appointment.objects.get()
        self.assertNotEqual(appointment.patient_id, owner.pk)
        self.assertEqual(appointment.patient.first_name, 'Different')
