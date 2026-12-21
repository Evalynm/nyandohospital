import django.core.validators
import insurance.models
import django.db.models.deletion
from django.db import migrations, models


def seed_providers(apps, schema_editor):
    Provider = apps.get_model('insurance', 'InsuranceProvider')
    Provider.objects.using(schema_editor.connection.alias).bulk_create([
        Provider(name=name, is_active=True)
        for name in ('SHA', 'Jubilee', 'AAR', 'Britam', 'Madison', 'CIC', 'APA', 'GA Insurance')
    ], ignore_conflicts=True)


class Migration(migrations.Migration):
    initial = True

    dependencies = [
        ('appointments', '0006_appointment_approved_status_label'),
        ('patients', '0001_initial'),
    ]

    operations = [
        migrations.CreateModel(
            name='InsuranceProvider',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('name', models.CharField(max_length=100, unique=True)),
                ('is_active', models.BooleanField(default=True, help_text='Active providers appear in patient forms.')),
                ('created_at', models.DateTimeField(auto_now_add=True)),
            ],
            options={'ordering': ['name']},
        ),
        migrations.CreateModel(
            name='PatientInsurance',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('has_insurance', models.BooleanField(default=False)),
                ('membership_number', models.CharField(blank=True, max_length=100)),
                ('policy_number', models.CharField(blank=True, max_length=100)),
                ('category', models.CharField(blank=True, choices=[('individual', 'Individual'), ('family', 'Family'), ('corporate', 'Corporate'), ('other', 'Other')], max_length=20)),
                ('card', models.FileField(blank=True, upload_to=insurance.models.insurance_card_path, validators=[django.core.validators.FileExtensionValidator(allowed_extensions=['pdf', 'jpg', 'jpeg', 'png', 'webp'])])),
                ('verification_status', models.CharField(choices=[('not_applicable', 'Not applicable'), ('pending', 'Pending verification'), ('verified', 'Verified'), ('rejected', 'Rejected')], default='not_applicable', max_length=20)),
                ('verification_note', models.CharField(blank=True, max_length=300)),
                ('updated_at', models.DateTimeField(auto_now=True)),
                ('patient', models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, related_name='insurance', to='patients.patient')),
                ('provider', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name='patient_insurances', to='insurance.insuranceprovider')),
            ],
            options={'verbose_name': 'patient insurance', 'verbose_name_plural': 'patient insurance'},
        ),
        migrations.CreateModel(
            name='AppointmentInsurance',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('appointment', models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, related_name='insurance_selection', to='appointments.appointment')),
                ('provider', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='appointment_insurances', to='insurance.insuranceprovider')),
            ],
            options={'verbose_name': 'appointment insurance', 'verbose_name_plural': 'appointment insurance'},
        ),
        migrations.RunPython(seed_providers, migrations.RunPython.noop),
    ]
