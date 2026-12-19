from django.contrib import admin

from .models import CareerOpportunity


@admin.register(CareerOpportunity)
class CareerOpportunityAdmin(admin.ModelAdmin):
    list_display = ('title', 'opportunity_type', 'department', 'application_deadline', 'is_published', 'created_at')
    list_filter = ('opportunity_type', 'is_published', 'department')
    search_fields = ('title', 'department', 'summary', 'description')
    list_editable = ('is_published',)
    readonly_fields = ('created_at',)
    fieldsets = (
        ('Opportunity', {'fields': ('title', 'opportunity_type', 'department', 'location', 'summary', 'description', 'requirements')}),
        ('Application', {'fields': ('application_deadline', 'is_published', 'created_at')}),
    )
