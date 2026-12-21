from datetime import date, datetime, time

from django.db.models import Count, Q
from django.utils import timezone


def admin_dashboard_context(request):
    """Provide compact appointment summaries to the Django admin index."""
    if request.path != '/admin/' or not request.user.is_active or not request.user.is_staff:
        return {}

    employee = getattr(request.user, 'employee_profile', None)
    is_hospital_admin = request.user.is_superuser or (
        employee and employee.is_approved and employee.role == 'administrator'
    )
    if not is_hospital_admin:
        return {}

    from appointments.models import Appointment
    from insurance.models import InsuranceProvider, PatientInsurance

    status_rows = dict(
        Appointment.objects.values_list('status').annotate(total=Count('pk'))
    )
    statuses = [
        ('Pending', 'requested', '#e9a23b'),
        ('Approved', 'confirmed', '#3887bd'),
        ('Completed', 'completed', '#32865b'),
        ('Rescheduled', 'rescheduled', '#8066b1'),
        ('Cancelled', 'cancelled', '#c55c50'),
    ]
    status_data = [
        {'label': label, 'count': status_rows.get(key, 0), 'color': color}
        for label, key, color in statuses
    ]
    maximum = max((item['count'] for item in status_data), default=0)
    for item in status_data:
        item['width'] = round(item['count'] * 100 / maximum) if maximum else 0

    first_month = timezone.localdate().replace(day=1)
    first_chart_year, first_chart_month = first_month.year, first_month.month - 5
    while first_chart_month <= 0:
        first_chart_year -= 1
        first_chart_month += 12
    first_chart_day = date(first_chart_year, first_chart_month, 1)
    chart_start = timezone.make_aware(
        datetime.combine(first_chart_day, time.min), timezone.get_current_timezone(),
    )
    # Group in Python: MariaDB installations without loaded zoneinfo tables
    # return NULL from CONVERT_TZ(), which breaks Django's TruncMonth().
    month_counts = {}
    for scheduled_for in Appointment.objects.filter(
        scheduled_for__gte=chart_start,
    ).values_list('scheduled_for', flat=True):
        key = timezone.localtime(scheduled_for).strftime('%Y-%m')
        month_counts[key] = month_counts.get(key, 0) + 1
    # Build the last six calendar months, including months with no appointments.
    months = []
    year, month = first_month.year, first_month.month
    for offset in range(5, -1, -1):
        y, m = year, month - offset
        while m <= 0:
            y -= 1
            m += 12
        key = f'{y:04d}-{m:02d}'
        months.append({'label': date(y, m, 1).strftime('%b'), 'count': month_counts.get(key, 0)})
    monthly_max = max((item['count'] for item in months), default=0)
    for item in months:
        item['height'] = max(4, round(item['count'] * 100 / monthly_max)) if monthly_max else 4

    return {
        'admin_dashboard': {
            'total': sum(status_rows.values()),
            'statuses': status_data,
            'months': months,
        },
        'insurance_dashboard': {
            'insured_patients': PatientInsurance.objects.filter(has_insurance=True).count(),
            'providers': InsuranceProvider.objects.annotate(
                patient_count=Count('patient_insurances', filter=Q(patient_insurances__has_insurance=True), distinct=True),
                appointment_count=Count('appointment_insurances', distinct=True),
            ),
        }
    }
