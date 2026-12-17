from django.db import migrations


def add_initial_catalog(apps, schema_editor):
    Department = apps.get_model('departments', 'Department')
    Service = apps.get_model('services', 'Service')

    general, _ = Department.objects.get_or_create(
        name='General Medicine',
        defaults={'description': 'Everyday, preventive, and primary healthcare.'},
    )
    family, _ = Department.objects.get_or_create(
        name='Maternal & Child Health',
        defaults={'description': 'Care and support for mothers, children, and families.'},
    )
    emergency, _ = Department.objects.get_or_create(
        name='Emergency Care',
        defaults={'description': 'Urgent assessment and treatment.'},
    )

    catalog = [
        ('Routine Health Check', general, 'Preventive checkups and general health reviews.'),
        ('Laboratory Testing', general, 'Diagnostic testing to support clinical care.'),
        ('Maternal & Child Health', family, 'Healthcare for mothers, infants, and children.'),
        ('Emergency Care', emergency, 'Urgent care when you need prompt attention.'),
    ]
    for name, department, description in catalog:
        Service.objects.get_or_create(
            name=name,
            defaults={'department_id': department.pk, 'description': description},
        )


class Migration(migrations.Migration):
    dependencies = [
        ('departments', '0001_initial'),
        ('services', '0001_initial'),
    ]

    operations = [migrations.RunPython(add_initial_catalog, migrations.RunPython.noop)]
