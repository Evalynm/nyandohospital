from datetime import date

from django.db.models import Count, Q
from django.db.models.functions import TruncMonth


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

    first_month = date.today().replace(day=1)
    month_counts = {
        row['month'].strftime('%Y-%m'): row['total']
        for row in Appointment.objects.filter(scheduled_for__date__gte=first_month.replace(
            year=first_month.year - 1 if first_month.month <= 6 else first_month.year,
            month=first_month.month + 6 if first_month.month <= 6 else first_month.month - 6,
        )).annotate(month=TruncMonth('scheduled_for')).values('month').annotate(total=Count('pk'))
    }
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
