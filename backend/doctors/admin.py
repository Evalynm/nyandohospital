from django.contrib import admin
from .models import Doctor


@admin.register(Doctor)
class DoctorAdmin(admin.ModelAdmin):
    list_display = ('last_name', 'first_name', 'specialty', 'department', 'phone', 'is_active')
    list_filter = ('is_active', 'department', 'specialty')
    search_fields = ('first_name', 'last_name', 'specialty', 'email', 'phone')
    autocomplete_fields = ('department',)
    fieldsets = (
        ('Profile', {'fields': ('first_name', 'last_name', 'specialty', 'qualifications', 'availability', 'department', 'photo_url', 'bio')}),
        ('Contact', {'fields': ('phone', 'email')}),
        ('Availability', {'fields': ('is_active',)}),
    )
