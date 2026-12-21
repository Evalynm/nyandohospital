from django.contrib import admin
from django.contrib.auth.models import Group, Permission
from django.contrib.contenttypes.models import ContentType

from .models import EmployeeProfile, Notification, PatientProfile


def sync_employee_access(profile):
    user = profile.user
    user.is_active = bool(profile.is_approved)
    user.is_staff = bool(user.is_superuser or (profile.is_approved and profile.role == EmployeeProfile.Role.ADMINISTRATOR))
    user.save(update_fields=['is_active', 'is_staff'])
    group, _created = Group.objects.get_or_create(name='Nyando Hospital Administrators')
    if profile.is_approved and profile.role == EmployeeProfile.Role.ADMINISTRATOR:
        app_labels = ('appointments', 'patients', 'departments', 'doctors', 'services', 'accounts', 'insurance', 'pages')
        content_types = ContentType.objects.filter(app_label__in=app_labels)
        permissions = Permission.objects.filter(content_type__in=content_types)
        group.permissions.set(permissions)
        user.groups.add(group)
    else:
        user.groups.remove(group)


@admin.register(EmployeeProfile)
class EmployeeProfileAdmin(admin.ModelAdmin):
    list_display = ('employee_id', 'user', 'role', 'department', 'is_approved', 'created_at')
    list_filter = ('role', 'department', 'is_approved')
    search_fields = ('employee_id', 'user__first_name', 'user__last_name', 'user__email', 'phone')
    autocomplete_fields = ('user', 'department', 'doctor')
    readonly_fields = ('created_at',)
    actions = ('approve_employees',)

    @admin.action(description='Approve selected employee accounts')
    def approve_employees(self, request, queryset):
        approved = 0
        for profile in queryset.select_related('user'):
            if profile.role == EmployeeProfile.Role.PENDING:
                continue
            profile.is_approved = True
            profile.save(update_fields=['is_approved'])
            sync_employee_access(profile)
            approved += 1
        self.message_user(request, f'Approved {approved} employee account(s). Assign a role before approving other accounts.')

    def save_model(self, request, obj, form, change):
        if obj.role == EmployeeProfile.Role.PENDING:
            obj.is_approved = False
        super().save_model(request, obj, form, change)
        sync_employee_access(obj)


@admin.register(PatientProfile)
class PatientProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'patient', 'gender', 'created_at')
    search_fields = ('user__email', 'patient__first_name', 'patient__last_name', 'patient__phone')
    autocomplete_fields = ('user', 'patient')


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ('title', 'user', 'appointment', 'is_read', 'created_at')
    list_filter = ('is_read', 'created_at')
    search_fields = ('title', 'message', 'user__email', 'appointment__reference')
    readonly_fields = ('created_at',)
