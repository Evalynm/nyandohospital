from django.db import migrations, models
from django.utils.text import slugify


def populate_slugs(apps, schema_editor):
    Service = apps.get_model('services', 'Service')
    used = set()
    for service in Service.objects.order_by('pk'):
        base = slugify(service.name) or f'service-{service.pk}'
        candidate = base
        suffix = 2
        while candidate in used:
            candidate = f'{base}-{suffix}'
            suffix += 1
        service.slug = candidate
        service.save(update_fields=['slug'])
        used.add(candidate)


class Migration(migrations.Migration):
    dependencies = [('services', '0004_add_service_slug')]

    operations = [
        migrations.RunPython(populate_slugs, migrations.RunPython.noop),
        migrations.AlterField(
            model_name='service',
            name='slug',
            field=models.SlugField(blank=True, max_length=180, unique=True),
        ),
    ]
