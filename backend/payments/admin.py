from django.contrib import admin
from .models import Payment


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ('created_at', 'patient', 'appointment', 'amount_kes', 'method', 'status')
    list_filter = ('status', 'method', 'created_at')
    search_fields = ('patient__first_name', 'patient__last_name', 'transaction_reference')
    autocomplete_fields = ('patient', 'appointment')
    readonly_fields = ('created_at',)
