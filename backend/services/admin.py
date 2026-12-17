from django.contrib import admin
from .models import Service


@admin.register(Service)
class ServiceAdmin(admin.ModelAdmin):
    list_display = ('name', 'department', 'fee_kes', 'is_available', 'is_proposed', 'sort_order')
    list_filter = ('is_available', 'is_proposed', 'department')
    search_fields = ('name', 'description', 'department__name')
    autocomplete_fields = ('department',)
    list_editable = ('is_available', 'is_proposed', 'sort_order')
    prepopulated_fields = {'slug': ('name',)}
