from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('appointments', '0005_maternity_appointment_details')]

    operations = [
        migrations.AlterField(
            model_name='appointment',
            name='status',
            field=models.CharField(
                choices=[
                    ('requested', 'Pending'), ('confirmed', 'Approved'),
                    ('completed', 'Completed'), ('cancelled', 'Cancelled'),
                    ('rescheduled', 'Rescheduled'),
                ], default='requested', max_length=16,
            ),
        ),
    ]
