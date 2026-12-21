from django import forms
from django.core.exceptions import ValidationError
from django.db.models import Q

from .models import InsuranceProvider, PatientInsurance


class PatientInsuranceForm(forms.ModelForm):
    class Meta:
        model = PatientInsurance
        fields = ('has_insurance', 'provider', 'membership_number', 'policy_number', 'category', 'card')
        widgets = {
            'membership_number': forms.TextInput(attrs={'autocomplete': 'off'}),
            'policy_number': forms.TextInput(attrs={'autocomplete': 'off'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        providers = InsuranceProvider.objects.filter(is_active=True)
        if self.instance.provider_id:
            providers = InsuranceProvider.objects.filter(Q(is_active=True) | Q(pk=self.instance.provider_id))
        self.fields['provider'].queryset = providers
        self.fields['provider'].label = 'Insurance provider'
        self.fields['membership_number'].label = 'Membership number'
        self.fields['policy_number'].label = 'Policy number'
        self.fields['category'].label = 'Insurance category'
        self.fields['card'].label = 'Upload insurance card'
        self.fields['provider'].required = False
        self.fields['membership_number'].required = False
        self.fields['policy_number'].required = False
        self.fields['category'].required = False
        self.fields['card'].required = False
        self.fields['card'].widget = forms.FileInput(attrs={'accept': '.pdf,.jpg,.jpeg,.png,.webp'})

    def clean_card(self):
        uploaded = self.cleaned_data.get('card')
        if uploaded and uploaded is not False and hasattr(uploaded, 'chunks'):
            try:
                PatientInsurance.validate_card_file(uploaded)
            except ValidationError:
                raise
        return uploaded

    def clean(self):
        cleaned = super().clean()
        if not cleaned.get('has_insurance'):
            return cleaned
        for field, label in (
            ('provider', 'insurance provider'),
            ('membership_number', 'membership number'),
            ('policy_number', 'policy number'),
            ('category', 'insurance category'),
        ):
            if not cleaned.get(field):
                self.add_error(field, f'Enter or select your {label}.')
        if not cleaned.get('card'):
            self.add_error('card', 'Upload your insurance card while insurance is enabled.')
        return cleaned

    def save(self, commit=True):
        insurance = super().save(commit=False)
        if insurance.has_insurance:
            if not self.instance.pk or any(
                name in self.changed_data
                for name in ('has_insurance', 'provider', 'membership_number', 'policy_number', 'category', 'card')
            ):
                insurance.verification_status = PatientInsurance.VerificationStatus.PENDING
                insurance.verification_note = ''
        else:
            insurance.provider = None
            insurance.membership_number = ''
            insurance.policy_number = ''
            insurance.category = ''
            insurance.verification_status = PatientInsurance.VerificationStatus.NOT_APPLICABLE
            insurance.verification_note = ''
            if insurance.card:
                insurance.card.delete(save=False)
                insurance.card = ''
        if commit:
            insurance.save()
        return insurance
