import secrets

from django.db import migrations, models


def backfill_references(apps, schema_editor):
    Appointment = apps.get_model('appointments', 'Appointment')
    database = schema_editor.connection.alias
    queryset = Appointment.objects.using(database)
    for appointment_id in queryset.filter(reference__isnull=True).values_list('pk', flat=True).iterator():
        reference = f'NH-{secrets.token_hex(5).upper()}'
        while queryset.filter(reference=reference).exists():
            reference = f'NH-{secrets.token_hex(5).upper()}'
        queryset.filter(pk=appointment_id).update(reference=reference)


class Migration(migrations.Migration):
    dependencies = [('appointments', '0003_appointment_reference_alter_appointment_status')]

    operations = [
        migrations.RunPython(backfill_references, migrations.RunPython.noop),
        migrations.AlterField(
            model_name='appointment', name='reference',
            field=models.CharField(blank=True, editable=False, max_length=16, unique=True),
        ),
    ]
