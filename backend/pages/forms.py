from django import forms
from django.core.validators import RegexValidator
from django.utils import timezone

from appointments.models import Appointment
from doctors.models import Doctor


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

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['doctor'].queryset = Doctor.objects.filter(is_active=True).select_related('department')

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
