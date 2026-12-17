import secrets

from django.db import models
from django.core.validators import RegexValidator


class Appointment(models.Model):
    class Status(models.TextChoices):
        REQUESTED = 'requested', 'Pending'
        CONFIRMED = 'confirmed', 'Confirmed'
        COMPLETED = 'completed', 'Completed'
        CANCELLED = 'cancelled', 'Cancelled'
        RESCHEDULED = 'rescheduled', 'Rescheduled'

    class PregnancyTrimester(models.TextChoices):
        FIRST = 'first', 'First trimester (weeks 1–12)'
        SECOND = 'second', 'Second trimester (weeks 13–27)'
        THIRD = 'third', 'Third trimester (weeks 28–birth)'

    reference = models.CharField(max_length=16, unique=True, blank=True, editable=False)

    patient = models.ForeignKey(
        'patients.Patient', on_delete=models.PROTECT, related_name='appointments'
    )
    doctor = models.ForeignKey(
        'doctors.Doctor', on_delete=models.PROTECT, related_name='appointments',
        null=True, blank=True
    )
    department = models.ForeignKey(
        'departments.Department', on_delete=models.SET_NULL, related_name='appointments',
        null=True, blank=True
    )
    service = models.ForeignKey(
        'services.Service', on_delete=models.SET_NULL,
        related_name='appointments', null=True, blank=True
    )
    scheduled_for = models.DateTimeField()
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.REQUESTED)
    reason = models.CharField(max_length=240, blank=True)
    is_maternity = models.BooleanField(default=False)
    mother_full_name = models.CharField(max_length=160, blank=True)
    mother_phone = models.CharField(
        max_length=30, blank=True,
        validators=[RegexValidator(r'^\+?[0-9\s()\-]{7,20}$', 'Enter a valid phone number.')],
    )
    mother_email = models.EmailField(blank=True)
    mother_date_of_birth = models.DateField(null=True, blank=True)
    pregnancy_trimester = models.CharField(max_length=16, choices=PregnancyTrimester.choices, blank=True)
    expected_delivery_date = models.DateField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-scheduled_for']

    def save(self, *args, **kwargs):
        if not self.reference:
            self.reference = f'NH-{secrets.token_hex(5).upper()}'
        return super().save(*args, **kwargs)

    def __str__(self):
        return f'{self.patient} - {self.scheduled_for:%Y-%m-%d %H:%M}'
