from django.conf import settings
from django.db import models


class PatientProfile(models.Model):
    class Gender(models.TextChoices):
        FEMALE = 'female', 'Female'
        MALE = 'male', 'Male'
        OTHER = 'other', 'Another identity'
        PREFER_NOT_TO_SAY = 'prefer_not_to_say', 'Prefer not to say'

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='patient_profile')
    patient = models.OneToOneField('patients.Patient', on_delete=models.CASCADE, related_name='portal_profile')
    gender = models.CharField(max_length=24, choices=Gender.choices, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f'Patient portal: {self.user.get_full_name() or self.user.username}'


class EmployeeProfile(models.Model):
    class Role(models.TextChoices):
        PENDING = 'pending', 'Needs role assignment'
        ADMINISTRATOR = 'administrator', 'Administrator'
        DOCTOR = 'doctor', 'Doctor'
        NURSE = 'nurse', 'Nurse'
        RECEPTIONIST = 'receptionist', 'Receptionist'
        LAB_TECHNICIAN = 'laboratory_technician', 'Laboratory Technician'
        PHARMACIST = 'pharmacist', 'Pharmacist'

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='employee_profile')
    employee_id = models.CharField(max_length=40, unique=True)
    phone = models.CharField(max_length=30)
    department = models.ForeignKey('departments.Department', on_delete=models.PROTECT, related_name='employee_profiles')
    job_title = models.CharField(max_length=100)
    role = models.CharField(max_length=32, choices=Role.choices, default=Role.PENDING)
    doctor = models.ForeignKey('doctors.Doctor', on_delete=models.SET_NULL, null=True, blank=True, related_name='employee_profiles')
    is_approved = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f'{self.employee_id} — {self.user.get_full_name() or self.user.username}'


class Notification(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='portal_notifications')
    appointment = models.ForeignKey('appointments.Appointment', on_delete=models.CASCADE, null=True, blank=True, related_name='notifications')
    title = models.CharField(max_length=160)
    message = models.CharField(max_length=500)
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return self.title
