from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('doctors', '0002_doctor_photo_url')]

    operations = [
        migrations.AddField(
            model_name='doctor', name='qualifications',
            field=models.CharField(blank=True, max_length=180),
        ),
        migrations.AddField(
            model_name='doctor', name='availability',
            field=models.CharField(blank=True, default='By appointment', max_length=120),
        ),
    ]
