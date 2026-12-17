from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('services', '0003_populate_medical_service_catalog')]

    operations = [
        migrations.AddField(
            model_name='service',
            name='slug',
            field=models.SlugField(blank=True, default='', max_length=180),
        ),
    ]
