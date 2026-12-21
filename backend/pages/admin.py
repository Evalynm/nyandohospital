from django.contrib import admin

from .models import CareerOpportunity, NewsletterSubscription, SiteContact


@admin.register(SiteContact)
class SiteContactAdmin(admin.ModelAdmin):
    fields = ('phone', 'email')

    def has_add_permission(self, request):
        return not SiteContact.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False

    def save_model(self, request, obj, form, change):
        obj.pk = 1
        super().save_model(request, obj, form, change)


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


@admin.register(NewsletterSubscription)
class NewsletterSubscriptionAdmin(admin.ModelAdmin):
    list_display = ('email', 'is_active', 'subscribed_at')
    list_filter = ('is_active', 'subscribed_at')
    search_fields = ('email',)
    list_editable = ('is_active',)
    readonly_fields = ('subscribed_at',)
