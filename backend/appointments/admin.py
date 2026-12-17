from django.contrib import admin
from .models import Appointment


@admin.register(Appointment)
class AppointmentAdmin(admin.ModelAdmin):
    list_display = ('reference', 'scheduled_for', 'patient', 'department', 'doctor', 'service', 'is_maternity', 'status')
    list_filter = ('status', 'is_maternity', 'scheduled_for', 'department', 'doctor', 'service')
    search_fields = (
        'patient__first_name', 'patient__last_name', 'patient__phone',
        'doctor__first_name', 'doctor__last_name', 'reference', 'mother_full_name', 'mother_phone', 'mother_email'
    )
    autocomplete_fields = ('patient', 'department', 'doctor', 'service')
    date_hierarchy = 'scheduled_for'
    list_select_related = ('patient', 'doctor', 'service')
