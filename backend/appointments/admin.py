from django.contrib import admin
from django.contrib import messages
from django.db import transaction
from .models import Appointment


@admin.register(Appointment)
class AppointmentAdmin(admin.ModelAdmin):
    list_display = ('reference', 'scheduled_for', 'patient', 'department', 'doctor', 'service', 'insurance_provider', 'is_maternity', 'status')
    list_filter = ('status', 'is_maternity', 'scheduled_for', 'department', 'doctor', 'service', 'insurance_selection__provider')
    search_fields = (
        'patient__first_name', 'patient__last_name', 'patient__phone',
        'doctor__first_name', 'doctor__last_name', 'reference', 'mother_full_name', 'mother_phone', 'mother_email'
    )
    autocomplete_fields = ('patient', 'department', 'doctor', 'service')
    # Date hierarchy truncation on MySQL/MariaDB calls CONVERT_TZ(), which
    # returns NULL when XAMPP's time zone tables aren't loaded. Keep the
    # date/time list filter, which works with Django's UTC-aware comparisons.
    list_select_related = ('patient', 'doctor', 'service', 'insurance_selection__provider')
    actions = ('approve_appointments',)

    @admin.display(description='Insurance provider')
    def insurance_provider(self, obj):
        selection = getattr(obj, 'insurance_selection', None)
        return selection.provider.name if selection else 'Self-pay'

    @admin.action(description='Approve selected pending appointments')
    def approve_appointments(self, request, queryset):
        pending = queryset.filter(status=Appointment.Status.REQUESTED).select_related('patient')
        approved = 0
        with transaction.atomic():
            for appointment in pending:
                appointment.status = Appointment.Status.CONFIRMED
                appointment.save(update_fields=['status'])
                approved += 1

        if approved:
            self.message_user(
                request,
                f'{approved} appointment' + (' was' if approved == 1 else 's were') + ' approved. Patients were notified in their portal.',
                messages.SUCCESS,
            )
        else:
            self.message_user(request, 'No pending appointments were selected.', messages.WARNING)
