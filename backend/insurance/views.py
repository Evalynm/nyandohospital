import mimetypes

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect
from django.views.decorators.http import require_POST

from accounts.models import EmployeeProfile
from .forms import PatientInsuranceForm
from .models import PatientInsurance


def _is_insurance_admin(user):
    if not user.is_active or not user.is_staff:
        return False
    if user.is_superuser:
        return True
    employee = getattr(user, 'employee_profile', None)
    return bool(employee and employee.is_approved and employee.role == EmployeeProfile.Role.ADMINISTRATOR)


@login_required
@require_POST
def update_patient_insurance(request):
    profile = getattr(request.user, 'patient_profile', None)
    if profile is None:
        raise PermissionDenied
    insurance = PatientInsurance.objects.filter(patient=profile.patient).first()
    form = PatientInsuranceForm(request.POST, request.FILES, instance=insurance or PatientInsurance(patient=profile.patient))
    if form.is_valid():
        record = form.save(commit=False)
        record.patient = profile.patient
        record.save()
        if record.has_insurance:
            messages.success(request, 'Your insurance details were updated and are awaiting verification.')
        else:
            messages.success(request, 'Your patient profile is now marked as having no medical insurance.')
    else:
        messages.error(request, 'Please correct the insurance details and try again.')
        for field_errors in form.errors.values():
            for error in field_errors:
                messages.error(request, error)
    return redirect('patient-dashboard')


@login_required
def insurance_card_file(request, insurance_id):
    insurance = get_object_or_404(PatientInsurance.objects.select_related('patient'), pk=insurance_id)
    patient_profile = getattr(request.user, 'patient_profile', None)
    is_owner = patient_profile and patient_profile.patient_id == insurance.patient_id
    if not is_owner and not _is_insurance_admin(request.user):
        raise Http404
    if not insurance.card:
        raise Http404
    content_type, _encoding = mimetypes.guess_type(insurance.card.name)
    response = FileResponse(insurance.card.open('rb'), content_type=content_type or 'application/octet-stream')
    response['Content-Disposition'] = f'attachment; filename="{insurance.card.name.rsplit("/", 1)[-1]}"'
    response['X-Content-Type-Options'] = 'nosniff'
    response['Cache-Control'] = 'private, no-store'
    return response
