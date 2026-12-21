from django.db import migrations


def set_pediatric_image(apps, schema_editor):
    Service = apps.get_model('services', 'Service')
    Service.objects.using(schema_editor.connection.alias).filter(
        slug='pediatric-services',
    ).update(image_path='images/pediatric-imaging-care.jpg')


def restore_pediatric_image(apps, schema_editor):
    Service = apps.get_model('services', 'Service')
    Service.objects.using(schema_editor.connection.alias).filter(
        slug='pediatric-services',
    ).update(image_path='images/outpatient-consultation.jpg')


class Migration(migrations.Migration):
    dependencies = [
        ('services', '0008_add_optician_services'),
    ]

    operations = [
        migrations.RunPython(set_pediatric_image, restore_pediatric_image),
    ]
