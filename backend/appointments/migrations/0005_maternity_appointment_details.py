from django.core.validators import RegexValidator
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('appointments', '0004_backfill_appointment_references'),
    ]

    operations = [
        migrations.AddField(
            model_name='appointment',
            name='is_maternity',
            field=models.BooleanField(default=False),
        ),
        migrations.AddField(
            model_name='appointment',
            name='mother_full_name',
            field=models.CharField(blank=True, max_length=160),
        ),
        migrations.AddField(
            model_name='appointment',
            name='mother_phone',
            field=models.CharField(blank=True, max_length=30, validators=[RegexValidator('^\\+?[0-9\\s()\\-]{7,20}$', 'Enter a valid phone number.')]),
        ),
        migrations.AddField(
            model_name='appointment',
            name='mother_email',
            field=models.EmailField(blank=True, max_length=254),
        ),
        migrations.AddField(
            model_name='appointment',
            name='mother_date_of_birth',
            field=models.DateField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name='appointment',
            name='pregnancy_trimester',
            field=models.CharField(blank=True, choices=[('first', 'First trimester (weeks 1–12)'), ('second', 'Second trimester (weeks 13–27)'), ('third', 'Third trimester (weeks 28–birth)')], max_length=16),
        ),
        migrations.AddField(
            model_name='appointment',
            name='expected_delivery_date',
            field=models.DateField(blank=True, null=True),
        ),
    ]
