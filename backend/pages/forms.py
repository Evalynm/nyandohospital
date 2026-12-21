from django import forms
from django.db.models import Q
from django.utils import timezone
from datetime import datetime
from django.core.validators import RegexValidator

from appointments.models import Appointment
from doctors.models import Doctor
from insurance.models import InsuranceProvider, PatientInsurance


class NewsletterSignupForm(forms.Form):
    email = forms.EmailField(
        max_length=254,
        widget=forms.EmailInput(attrs={
            'placeholder': 'Enter your email address',
            'autocomplete': 'email',
            'aria-label': 'Email address for hospital updates',
        }),
    )
    consent = forms.BooleanField(label='I agree to receive hospital updates by email.')


class MaternityAppointmentForm(forms.Form):
    mother_full_name = forms.CharField(max_length=160, label="Mother’s full name")
    mother_phone = forms.CharField(
        max_length=30, label='Phone number',
        validators=[RegexValidator(r'^\+?[0-9\s()\-]{7,20}$', 'Enter a valid phone number.')],
    )
    mother_email = forms.EmailField(label='Email address')
    mother_date_of_birth = forms.DateField(
        label='Date of birth', widget=forms.DateInput(attrs={'type': 'date'}),
    )
    pregnancy_trimester = forms.ChoiceField(label='Pregnancy stage', choices=Appointment.PregnancyTrimester.choices)
    expected_delivery_date = forms.DateField(
        label='Expected delivery date', widget=forms.DateInput(attrs={'type': 'date'}),
    )
    preferred_date = forms.DateField(
        label='Preferred appointment date', widget=forms.DateInput(attrs={'type': 'date'}),
    )
    doctor = forms.ModelChoiceField(
        label='Preferred doctor', queryset=Doctor.objects.none(), required=False,
        empty_label='No preference',
    )
    additional_information = forms.CharField(
        label='Additional information', max_length=240, required=False,
        widget=forms.Textarea(attrs={'rows': 3}),
    )

    def __init__(self, *args, patient=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['doctor'].queryset = Doctor.objects.filter(is_active=True).select_related('department')
        coverage = PatientInsurance.objects.filter(patient=patient, has_insurance=True).first() if patient else None
        if coverage and coverage.verification_status != PatientInsurance.VerificationStatus.REJECTED:
            self.fields['insurance_provider'] = forms.ModelChoiceField(
                queryset=InsuranceProvider.objects.filter(is_active=True), required=False,
                label='Insurance provider for this appointment', empty_label='Self-pay / do not use insurance',
                initial=coverage.provider_id,
            )

    def clean_mother_date_of_birth(self):
        date_of_birth = self.cleaned_data['mother_date_of_birth']
        if date_of_birth >= timezone.localdate():
            raise forms.ValidationError('Enter a date of birth in the past.')
        return date_of_birth

    def clean_preferred_date(self):
        preferred_date = self.cleaned_data['preferred_date']
        if preferred_date < timezone.localdate():
            raise forms.ValidationError('Choose today or a future date.')
        return preferred_date

    def clean(self):
        cleaned = super().clean()
        delivery = cleaned.get('expected_delivery_date')
        visit = cleaned.get('preferred_date')
        today = timezone.localdate()
        if delivery and delivery <= today:
            self.add_error('expected_delivery_date', 'Enter a future expected delivery date.')
        if delivery and visit and delivery < visit:
            self.add_error('expected_delivery_date', 'Expected delivery date should be on or after the appointment date.')
        return cleaned


DENTAL_SERVICES = (
    ('General Dental Checkups', 'General Dental Checkups'),
    ('Teeth Cleaning and Polishing', 'Teeth Cleaning and Polishing'),
    ('Tooth Extraction', 'Tooth Extraction'),
    ('Tooth Filling', 'Tooth Filling'),
    ('Root Canal Treatment', 'Root Canal Treatment'),
    ('Teeth Whitening', 'Teeth Whitening'),
    ('Braces and Orthodontics', 'Braces and Orthodontics'),
    ("Children's Dental Care", "Children's Dental Care"),
    ('Emergency Dental Care', 'Emergency Dental Care'),
    ('Gum Disease Treatment', 'Gum Disease Treatment'),
)


class DentalAppointmentForm(forms.Form):
    full_name = forms.CharField(max_length=160, label='Patient full name')
    phone = forms.CharField(max_length=30, validators=[RegexValidator(r'^\+?[0-9\s()\-]{7,20}$', 'Enter a valid phone number.')])
    email = forms.EmailField(label='Email address')
    service_name = forms.ChoiceField(choices=DENTAL_SERVICES, label='Dental service required')
    dentist = forms.ModelChoiceField(queryset=Doctor.objects.none(), required=False, empty_label='No preference', label='Preferred dentist')
    preferred_date = forms.DateField(widget=forms.DateInput(attrs={'type': 'date'}), label='Appointment date')
    preferred_time = forms.TimeField(widget=forms.TimeInput(attrs={'type': 'time'}), label='Preferred time')
    additional_information = forms.CharField(max_length=180, required=False, widget=forms.Textarea(attrs={'rows': 3}), label='Additional information')

    def __init__(self, *args, patient=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.patient = patient
        self.fields['dentist'].queryset = Doctor.objects.filter(is_active=True).filter(
            Q(specialty__icontains='dent') | Q(department__name__icontains='dent')
        ).select_related('department')
        coverage = PatientInsurance.objects.filter(patient=patient, has_insurance=True).first() if patient else None
        if coverage and coverage.verification_status != PatientInsurance.VerificationStatus.REJECTED:
            self.fields['insurance_provider'] = forms.ModelChoiceField(
                queryset=InsuranceProvider.objects.filter(is_active=True), required=False,
                label='Insurance provider for this appointment', empty_label='Self-pay / do not use insurance',
                initial=coverage.provider_id,
            )
        if patient:
            self.initial.setdefault('full_name', f'{patient.first_name} {patient.last_name}'.strip())
            self.initial.setdefault('phone', patient.phone)
            self.initial.setdefault('email', patient.email)

    def clean_preferred_date(self):
        date = self.cleaned_data['preferred_date']
        if date < timezone.localdate():
            raise forms.ValidationError('Choose today or a future date.')
        return date

    def clean(self):
        cleaned = super().clean()
        dentist = cleaned.get('dentist')
        date = cleaned.get('preferred_date')
        visit_time = cleaned.get('preferred_time')
        if dentist and date and visit_time:
            scheduled_for = timezone.make_aware(datetime.combine(date, visit_time), timezone.get_current_timezone())
            if Appointment.objects.filter(doctor=dentist, scheduled_for=scheduled_for).exclude(
                status__in=(Appointment.Status.CANCELLED, Appointment.Status.COMPLETED)
            ).exists():
                self.add_error('preferred_time', 'That dentist already has an appointment at this time. Choose another time.')
        return cleaned
