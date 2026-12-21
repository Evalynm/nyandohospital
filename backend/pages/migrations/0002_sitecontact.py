import django.core.validators
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ('pages', '0001_initial'),
    ]

    operations = [
        migrations.CreateModel(
            name='SiteContact',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('phone', models.CharField(
                    default='+254 700 000 000', max_length=30,
                    validators=[django.core.validators.RegexValidator(r'^\+?[0-9\s()\-]{7,30}$', 'Enter a valid phone number.')],
                )),
                ('email', models.EmailField(default='info@nyandohospital.co.ke', max_length=254)),
            ],
            options={
                'verbose_name': 'website contact details',
                'verbose_name_plural': 'website contact details',
            },
        ),
    ]
