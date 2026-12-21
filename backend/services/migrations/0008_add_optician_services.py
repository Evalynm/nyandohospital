from django.db import migrations


def add_optician_service(apps, schema_editor):
    Department = apps.get_model('departments', 'Department')
    Service = apps.get_model('services', 'Service')
    department = Department.objects.filter(name='General Medicine').first()
    Service.objects.get_or_create(
        slug='optician-services',
        defaults={
            'name': 'Optician Services',
            'department': department,
            'description': 'Vision checks, optical guidance, and eyewear support for adults and children.',
            'details': (
                'Vision screening and eye checks\n'
                'Prescription eyewear guidance\n'
                'Eyeglass frame selection and fitting\n'
                'Myopia and common vision concern assessment\n'
                'Referral guidance when specialist eye care is needed'
            ),
            'image_path': 'images/optician-equipment.jpg',
            'is_available': True,
            'is_proposed': False,
            'sort_order': 13,
        },
    )


class Migration(migrations.Migration):
    dependencies = [
        ('departments', '0002_seed_initial_catalog'),
        ('services', '0007_set_service_photos'),
    ]

    operations = [migrations.RunPython(add_optician_service, migrations.RunPython.noop)]
