import os
import uuid

from django.core.validators import FileExtensionValidator, RegexValidator
from django.db import models


def insurance_card_path(instance, filename):
    extension = os.path.splitext(filename)[1].lower()
    return f'insurance_cards/{instance.patient_id}/{uuid.uuid4().hex}{extension}'


class InsuranceProvider(models.Model):
    name = models.CharField(max_length=100, unique=True)
    is_active = models.BooleanField(default=True, help_text='Active providers appear in patient forms.')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return self.name


class PatientInsurance(models.Model):
    class VerificationStatus(models.TextChoices):
        NOT_APPLICABLE = 'not_applicable', 'Not applicable'
        PENDING = 'pending', 'Pending verification'
        VERIFIED = 'verified', 'Verified'
        REJECTED = 'rejected', 'Rejected'

    class Category(models.TextChoices):
        INDIVIDUAL = 'individual', 'Individual'
        FAMILY = 'family', 'Family'
        CORPORATE = 'corporate', 'Corporate'
        OTHER = 'other', 'Other'

    @staticmethod
    def validate_card_file(upload):
        if upload.size > 5 * 1024 * 1024:
            from django.core.exceptions import ValidationError
            raise ValidationError('Insurance cards must be 5 MB or smaller.')
        extension = os.path.splitext(upload.name)[1].lower()
        upload.seek(0)
        signature = upload.read(12)
        upload.seek(0)
        signatures = {
            '.pdf': signature.startswith(b'%PDF-'),
            '.jpg': signature.startswith(b'\xff\xd8\xff'),
            '.jpeg': signature.startswith(b'\xff\xd8\xff'),
            '.png': signature.startswith(b'\x89PNG\r\n\x1a\n'),
            '.webp': signature.startswith(b'RIFF') and signature[8:12] == b'WEBP',
        }
        if not signatures.get(extension, False):
            from django.core.exceptions import ValidationError
            raise ValidationError('Upload a valid PDF, JPG, PNG, or WebP insurance card.')

    patient = models.OneToOneField('patients.Patient', on_delete=models.CASCADE, related_name='insurance')
    has_insurance = models.BooleanField(default=False)
    provider = models.ForeignKey(
        InsuranceProvider, on_delete=models.PROTECT, related_name='patient_insurances',
        null=True, blank=True,
    )
    membership_number = models.CharField(max_length=100, blank=True)
    policy_number = models.CharField(max_length=100, blank=True)
    category = models.CharField(max_length=20, choices=Category.choices, blank=True)
    card = models.FileField(
        upload_to=insurance_card_path, blank=True,
        validators=[FileExtensionValidator(allowed_extensions=['pdf', 'jpg', 'jpeg', 'png', 'webp'])],
    )
    verification_status = models.CharField(
        max_length=20, choices=VerificationStatus.choices, default=VerificationStatus.NOT_APPLICABLE,
    )
    verification_note = models.CharField(max_length=300, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'patient insurance'
        verbose_name_plural = 'patient insurance'

    def __str__(self):
        return f'{self.patient} — {self.provider or "No insurance"}'


class AppointmentInsurance(models.Model):
    appointment = models.OneToOneField(
        'appointments.Appointment', on_delete=models.CASCADE, related_name='insurance_selection',
    )
    provider = models.ForeignKey(
        InsuranceProvider, on_delete=models.PROTECT, related_name='appointment_insurances',
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'appointment insurance'
        verbose_name_plural = 'appointment insurance'

    def __str__(self):
        return f'{self.appointment.reference} — {self.provider.name}'
