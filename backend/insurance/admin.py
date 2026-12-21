import csv

from django.contrib import admin, messages
from django.db.models import Count, Q
from django.http import HttpResponse
from django.urls import reverse
from django.utils.html import format_html

from accounts.models import Notification, PatientProfile
from .models import AppointmentInsurance, InsuranceProvider, PatientInsurance


@admin.register(InsuranceProvider)
class InsuranceProviderAdmin(admin.ModelAdmin):
    list_display = ('name', 'is_active', 'patient_count', 'appointment_count', 'created_at')
    list_filter = ('is_active',)
    search_fields = ('name',)
    list_editable = ('is_active',)
    actions = ('export_usage_report',)
    readonly_fields = ('created_at', 'patient_count', 'appointment_count')

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(
            _patients=Count('patient_insurances', filter=Q(patient_insurances__has_insurance=True), distinct=True),
            _appointments=Count('appointment_insurances', distinct=True),
        )

    @admin.display(description='Patients', ordering='_patients')
    def patient_count(self, obj):
        return obj._patients

    @admin.display(description='Appointments', ordering='_appointments')
    def appointment_count(self, obj):
        return obj._appointments

    @admin.action(description='Export selected insurance usage report (CSV)')
    def export_usage_report(self, request, queryset):
        response = HttpResponse(content_type='text/csv; charset=utf-8')
        response['Content-Disposition'] = 'attachment; filename="insurance-usage-report.csv"'
        writer = csv.writer(response)
        writer.writerow(('Provider', 'Active', 'Insured patients', 'Appointments'))
        for provider in queryset.annotate(
            patients=Count('patient_insurances', filter=Q(patient_insurances__has_insurance=True), distinct=True),
            appointments=Count('appointment_insurances', distinct=True),
        ).order_by('name'):
            writer.writerow((provider.name, 'Yes' if provider.is_active else 'No', provider.patients, provider.appointments))
        return response


@admin.register(PatientInsurance)
class PatientInsuranceAdmin(admin.ModelAdmin):
    list_display = ('patient', 'provider', 'membership_number', 'policy_number', 'category', 'verification_status', 'card_secure_link')
    list_filter = ('has_insurance', 'provider', 'verification_status', 'category')
    search_fields = ('patient__first_name', 'patient__last_name', 'patient__email', 'patient__phone', 'membership_number', 'policy_number')
    list_select_related = ('patient', 'provider')
    readonly_fields = ('verification_status', 'updated_at', 'card_secure_link')
    exclude = ('card',)
    actions = ('mark_verified', 'mark_rejected', 'mark_pending')

    @admin.display(description='Insurance card')
    def card_secure_link(self, obj):
        if not obj or not obj.card:
            return 'No card uploaded'
        url = reverse('insurance-card-file', args=(obj.pk,))
        return format_html('<a href="{}">Download private card</a>', url)

    def save_model(self, request, obj, form, change):
        previous = None
        if change:
            previous = PatientInsurance.objects.filter(pk=obj.pk).values_list('verification_status', flat=True).first()
        super().save_model(request, obj, form, change)
        if change and previous != obj.verification_status:
            self._notify_patient(obj, obj.verification_status)

    def _notify_patient(self, insurance, status):
        profile = PatientProfile.objects.filter(patient=insurance.patient).first()
        if not profile:
            return
        messages_by_status = {
            PatientInsurance.VerificationStatus.PENDING: ('Insurance review pending', 'Your insurance information is awaiting verification.'),
            PatientInsurance.VerificationStatus.VERIFIED: ('Insurance verified', 'Your insurance information has been verified by the hospital.'),
            PatientInsurance.VerificationStatus.REJECTED: ('Insurance needs attention', insurance.verification_note or 'Your insurance information could not be verified. Please update your details or contact the hospital.'),
        }
        title, message = messages_by_status.get(status, ('Insurance status updated', 'Your insurance status was updated.'))
        Notification.objects.create(user=profile.user, title=title, message=message)

    def _set_status(self, request, queryset, status, label):
        updated = 0
        for insurance in queryset.select_related('patient'):
            if not insurance.has_insurance:
                continue
            insurance.verification_status = status
            insurance.save(update_fields=['verification_status', 'updated_at'])
            self._notify_patient(insurance, status)
            updated += 1
        self.message_user(request, f'{updated} patient insurance record(s) marked {label}.', messages.SUCCESS)

    @admin.action(description='Verify selected insurance records')
    def mark_verified(self, request, queryset):
        self._set_status(request, queryset, PatientInsurance.VerificationStatus.VERIFIED, 'verified')

    @admin.action(description='Reject selected insurance records')
    def mark_rejected(self, request, queryset):
        self._set_status(request, queryset, PatientInsurance.VerificationStatus.REJECTED, 'rejected')

    @admin.action(description='Mark selected insurance records as pending')
    def mark_pending(self, request, queryset):
        self._set_status(request, queryset, PatientInsurance.VerificationStatus.PENDING, 'pending')


@admin.register(AppointmentInsurance)
class AppointmentInsuranceAdmin(admin.ModelAdmin):
    list_display = ('appointment', 'patient_name', 'provider', 'appointment_date')
    list_filter = ('provider', 'appointment__status', 'appointment__scheduled_for')
    search_fields = ('appointment__reference', 'appointment__patient__first_name', 'appointment__patient__last_name', 'provider__name')
    list_select_related = ('provider', 'appointment', 'appointment__patient')

    @admin.display(description='Patient', ordering='appointment__patient__last_name')
    def patient_name(self, obj):
        return obj.appointment.patient

    @admin.display(description='Appointment date', ordering='appointment__scheduled_for')
    def appointment_date(self, obj):
        return obj.appointment.scheduled_for
