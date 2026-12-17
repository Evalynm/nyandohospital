from django.db import migrations


PHOTOS = {
    'outpatient-services': 'images/outpatient-consultation.jpg',
    'emergency-services': 'images/emergency-response-team.jpg',
    'maternity-and-reproductive-health': 'images/community-outreach-clinic.jpg',
    'pediatric-services': 'images/outpatient-consultation.jpg',
    'laboratory-services': 'images/clinician-profile.jpg',
    'radiology-and-imaging': 'images/outpatient-checkup.jpg',
    'pharmacy-services': 'images/pharmacy-team.jpg',
    'dental-services': 'images/clinician-profile.jpg',
    'surgical-services': 'images/operating-room-care.jpg',
    'inpatient-services': 'images/services-patient-room.jpg',
    'physiotherapy-and-rehabilitation': 'images/community-health-outreach.jpg',
    'nutrition-and-dietetics': 'images/community-outreach-clinic.jpg',
}


def assign_photos(apps, schema_editor):
    Service = apps.get_model('services', 'Service')
    for slug, image_path in PHOTOS.items():
        Service.objects.filter(slug=slug).update(image_path=image_path)


class Migration(migrations.Migration):
    dependencies = [('services', '0006_service_image_path')]

    operations = [migrations.RunPython(assign_photos, migrations.RunPython.noop)]
