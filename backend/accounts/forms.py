from django import forms
import re

from django.contrib.auth import get_user_model
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db import transaction

from departments.models import Department
from patients.models import Patient
from insurance.models import InsuranceProvider, PatientInsurance
from .models import EmployeeProfile, PatientProfile

User = get_user_model()


class PortalLoginForm(AuthenticationForm):
    username = forms.CharField(label='Email address or username', widget=forms.TextInput(attrs={'autocomplete': 'username', 'autofocus': True}))

    def clean_username(self):
        """Resolve email and username logins case-insensitively."""
        from django.contrib.auth import get_user_model

        identifier = self.cleaned_data['username'].strip()
        UserModel = get_user_model()
        user = UserModel._default_manager.filter(username__iexact=identifier).first()
        if user is None and '@' in identifier:
            user = UserModel._default_manager.filter(email__iexact=identifier).first()
        return user.get_username() if user else identifier

    def clean(self):
        try:
            return super().clean()
        except ValidationError:
            # Inactive employee accounts are intentionally blocked until
            # approval. Explain that state when the supplied password is valid
            # instead of showing Django's generic bad-credentials message.
            identifier = self.cleaned_data.get('username', '').strip()
            password = self.cleaned_data.get('password', '')
            user = User.objects.filter(username__iexact=identifier).first()
            if user and not user.is_active and password and user.check_password(password):
                employee = EmployeeProfile.objects.filter(user=user).first()
                if employee and not employee.is_approved:
                    raise ValidationError(
                        'Your employee account is awaiting administrator approval. You can sign in after it is approved.'
                    )
                raise ValidationError(
                    'This account is inactive. Contact the hospital team for help signing in.'
                )
            raise


class PatientRegistrationForm(forms.Form):
    full_name = forms.CharField(max_length=160, label='Full name')
    email = forms.EmailField()
    phone = forms.CharField(max_length=30)
    date_of_birth = forms.DateField(widget=forms.DateInput(attrs={'type': 'date'}))
    gender = forms.ChoiceField(choices=[('', 'Choose if you wish')] + list(PatientProfile.Gender.choices), required=False)
    has_insurance = forms.BooleanField(required=False, label='I have medical insurance')
    provider = forms.ModelChoiceField(queryset=InsuranceProvider.objects.filter(is_active=True), required=False, label='Insurance provider')
    membership_number = forms.CharField(max_length=100, required=False, label='Membership number')
    policy_number = forms.CharField(max_length=100, required=False, label='Policy number')
    category = forms.ChoiceField(choices=[('', 'Select a category')] + list(PatientInsurance.Category.choices), required=False, label='Insurance category')
    card = forms.FileField(required=False, label='Upload insurance card', widget=forms.ClearableFileInput(attrs={'accept': '.pdf,.jpg,.jpeg,.png,.webp'}))
    password1 = forms.CharField(label='Password', widget=forms.PasswordInput(attrs={'autocomplete': 'new-password'}))
    password2 = forms.CharField(label='Confirm password', widget=forms.PasswordInput(attrs={'autocomplete': 'new-password'}))

    def clean_date_of_birth(self):
        from django.utils import timezone
        date_of_birth = self.cleaned_data['date_of_birth']
        if date_of_birth >= timezone.localdate():
            raise ValidationError('Enter a date of birth in the past.')
        return date_of_birth

    def clean_email(self):
        email = self.cleaned_data['email'].strip().lower()
        if len(email) > 150:
            raise ValidationError('Use an email address with no more than 150 characters.')
        if User.objects.filter(email__iexact=email).exists():
            raise ValidationError('An account with this email already exists.')
        return email

    def clean_phone(self):
        phone = self.cleaned_data['phone'].strip()
        if not re.fullmatch(r'[+\d][\d\s()\-]{6,29}', phone):
            raise ValidationError('Enter a valid phone number.')
        return phone

    def clean_card(self):
        upload = self.cleaned_data.get('card')
        if upload:
            PatientInsurance.validate_card_file(upload)
        return upload

    def clean(self):
        cleaned = super().clean()
        password = cleaned.get('password1')
        if password and cleaned.get('password2') and password != cleaned['password2']:
            self.add_error('password2', 'The passwords do not match.')
        if password:
            candidate = User(username=(cleaned.get('email') or 'patient'), email=cleaned.get('email', ''), first_name=(cleaned.get('full_name') or '').split(' ')[0])
            try:
                validate_password(password, candidate)
            except ValidationError as error:
                self.add_error('password1', error)
        if cleaned.get('has_insurance'):
            for field, label in (
                ('provider', 'insurance provider'),
                ('membership_number', 'membership number'),
                ('policy_number', 'policy number'),
                ('category', 'insurance category'),
                ('card', 'insurance card'),
            ):
                if not cleaned.get(field):
                    self.add_error(field, f'Enter or select your {label}.')
        return cleaned

    @transaction.atomic
    def save(self):
        parts = self.cleaned_data['full_name'].strip().split()
        user = User.objects.create_user(
            username=self.cleaned_data['email'], email=self.cleaned_data['email'],
            password=self.cleaned_data['password1'], first_name=parts[0], last_name=' '.join(parts[1:]),
        )
        patient = Patient.objects.create(
            first_name=parts[0], last_name=' '.join(parts[1:]) or parts[0],
            email=self.cleaned_data['email'], phone=self.cleaned_data['phone'],
            date_of_birth=self.cleaned_data['date_of_birth'],
        )
        PatientProfile.objects.create(user=user, patient=patient, gender=self.cleaned_data.get('gender', ''))
        insured = self.cleaned_data.get('has_insurance', False)
        PatientInsurance.objects.create(
            patient=patient,
            has_insurance=insured,
            provider=self.cleaned_data.get('provider') if insured else None,
            membership_number=self.cleaned_data.get('membership_number', '') if insured else '',
            policy_number=self.cleaned_data.get('policy_number', '') if insured else '',
            category=self.cleaned_data.get('category', '') if insured else '',
            card=self.cleaned_data.get('card') if insured else None,
            verification_status=PatientInsurance.VerificationStatus.PENDING if insured else PatientInsurance.VerificationStatus.NOT_APPLICABLE,
        )
        return user


class EmployeeRegistrationForm(forms.Form):
    full_name = forms.CharField(max_length=160)
    employee_id = forms.CharField(max_length=40)
    email = forms.EmailField()
    phone = forms.CharField(max_length=30)
    department = forms.ModelChoiceField(queryset=Department.objects.filter(is_active=True))
    job_title = forms.CharField(max_length=100, label='Job position')
    password1 = forms.CharField(label='Password', widget=forms.PasswordInput(attrs={'autocomplete': 'new-password'}))
    password2 = forms.CharField(label='Confirm password', widget=forms.PasswordInput(attrs={'autocomplete': 'new-password'}))

    def clean_employee_id(self):
        employee_id = self.cleaned_data['employee_id'].strip()
        if EmployeeProfile.objects.filter(employee_id__iexact=employee_id).exists():
            raise ValidationError('This employee ID is already registered.')
        return employee_id

    def clean_email(self):
        email = self.cleaned_data['email'].strip().lower()
        if len(email) > 150:
            raise ValidationError('Use an email address with no more than 150 characters.')
        if User.objects.filter(email__iexact=email).exists():
            raise ValidationError('An account with this email already exists.')
        return email

    def clean_phone(self):
        phone = self.cleaned_data['phone'].strip()
        if not re.fullmatch(r'[+\d][\d\s()\-]{6,29}', phone):
            raise ValidationError('Enter a valid phone number.')
        return phone

    def clean(self):
        cleaned = super().clean()
        password = cleaned.get('password1')
        if password and cleaned.get('password2') and password != cleaned['password2']:
            self.add_error('password2', 'The passwords do not match.')
        if password:
            candidate = User(username=(cleaned.get('email') or 'employee'), email=cleaned.get('email', ''), first_name=(cleaned.get('full_name') or '').split(' ')[0])
            try:
                validate_password(password, candidate)
            except ValidationError as error:
                self.add_error('password1', error)
        return cleaned

    @transaction.atomic
    def save(self):
        parts = self.cleaned_data['full_name'].strip().split()
        user = User.objects.create_user(
            username=self.cleaned_data['email'], email=self.cleaned_data['email'],
            password=self.cleaned_data['password1'], first_name=parts[0], last_name=' '.join(parts[1:]),
            is_active=False,
        )
        EmployeeProfile.objects.create(
            user=user, employee_id=self.cleaned_data['employee_id'], phone=self.cleaned_data['phone'],
            department=self.cleaned_data['department'], job_title=self.cleaned_data['job_title'],
            is_approved=False,
        )
        return user
