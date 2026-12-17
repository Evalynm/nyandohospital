from django.db import migrations


CORE = [
    {
        'old_name': 'Routine Health Check', 'name': 'Outpatient Services', 'sort_order': 1,
        'department': 'General Medicine',
        'description': 'Accessible care for common health concerns and routine visits.',
        'details': 'General medical consultations\nDiagnosis and treatment\nRoutine medical checkups\nMinor illness management\nFollow-up consultations',
    },
    {
        'old_name': 'Emergency Care', 'name': 'Emergency Services', 'sort_order': 2,
        'department': 'Emergency Care',
        'description': 'Prompt assessment and care for urgent medical needs.',
        'details': 'Emergency medical care\nAccident management\nFirst aid\nWound management\nEmergency stabilization',
    },
    {
        'old_name': 'Maternal & Child Health', 'name': 'Maternity and Reproductive Health', 'sort_order': 3,
        'department': 'Maternal & Child Health',
        'description': 'Supportive care for women, mothers, and families.',
        'details': 'Antenatal care\nPostnatal care\nNormal delivery\nFamily planning\nMaternal health consultations\nGynecological services',
    },
    {
        'name': 'Pediatric Services', 'sort_order': 4,
        'department': 'Maternal & Child Health',
        'description': 'Healthcare for children from newborn care through childhood.',
        'details': 'Child health checkups\nChildhood immunization\nGrowth monitoring\nTreatment of childhood illnesses\nNewborn care',
    },
    {
        'old_name': 'Laboratory Testing', 'name': 'Laboratory Services', 'sort_order': 5,
        'department': 'General Medicine',
        'description': 'Laboratory tests and diagnostic investigations to support care.',
        'details': 'Blood tests\nUrine tests\nStool tests\nMalaria testing\nBlood sugar testing\nDiagnostic investigations',
    },
    {
        'name': 'Radiology and Imaging', 'sort_order': 6,
        'department': 'General Medicine',
        'description': 'Imaging services to support diagnosis and clinical decisions.',
        'details': 'Ultrasound scans\nX-ray services\nDiagnostic imaging\nPregnancy scans',
    },
    {
        'name': 'Pharmacy Services', 'sort_order': 7,
        'department': 'General Medicine',
        'description': 'Guidance and support for prescribed medicines.',
        'details': 'Prescription medication dispensing\nMedication counselling\nPrescription management\nMedicine availability enquiries',
    },
    {
        'name': 'Dental Services', 'sort_order': 8,
        'department': 'General Medicine',
        'description': 'Dental care and oral health support.',
        'details': 'Dental checkups\nTooth extraction\nScaling and polishing\nDental fillings\nOral health education',
    },
    {
        'name': 'Surgical Services', 'sort_order': 9,
        'department': 'Emergency Care',
        'description': 'Assessment and care for minor surgical needs.',
        'details': 'Minor surgical procedures\nWound suturing\nPre-operative assessment\nPost-operative care',
    },
    {
        'name': 'Inpatient Services', 'sort_order': 10,
        'department': 'General Medicine',
        'description': 'Care and monitoring for patients who need admission.',
        'details': 'Patient admission\nGeneral nursing care\nBedside monitoring\nRecovery and observation',
    },
    {
        'name': 'Physiotherapy and Rehabilitation', 'sort_order': 11,
        'department': 'General Medicine',
        'description': 'Support to improve mobility, function, and recovery.',
        'details': 'Physical rehabilitation\nInjury recovery\nMobility exercises\nPain management support',
    },
    {
        'name': 'Nutrition and Dietetics', 'sort_order': 12,
        'department': 'General Medicine',
        'description': 'Nutrition guidance tailored to health and wellbeing.',
        'details': 'Nutritional assessment\nDietary counselling\nWeight management\nTherapeutic meal planning',
    },
]

PROPOSED = [
    ('HIV Testing and Counselling', 'HIV testing\nConfidential counselling'),
    ('TB Screening and Care', 'TB screening\nCare coordination'),
    ('Diabetes Management', 'Diabetes screening\nOngoing management support'),
    ('Hypertension Management', 'Blood pressure screening\nOngoing management support'),
    ('Immunization Programmes', 'Routine immunization\nCommunity vaccination programmes'),
    ('Occupational Health', 'Workplace health assessments\nOccupational health advice'),
    ('Ambulance Services', 'Emergency transport coordination\nPre-hospital support'),
    ('Mental Health Counselling', 'Mental health assessment\nCounselling and referral'),
    ('Health Education and Community Outreach', 'Health education\nCommunity outreach programmes'),
]


def populate_catalog(apps, schema_editor):
    Department = apps.get_model('departments', 'Department')
    Service = apps.get_model('services', 'Service')
    departments = {item.name: item for item in Department.objects.all()}

    for item in CORE:
        data = item.copy()
        old_name = data.pop('old_name', None)
        department_name = data.pop('department')
        department = departments.get(department_name)
        existing = Service.objects.filter(name=old_name).first() if old_name else None
        if existing:
            existing.name = data['name']
            for key, value in data.items():
                setattr(existing, key, value)
            existing.department = department
            existing.is_available = True
            existing.is_proposed = False
            existing.save()
        else:
            Service.objects.update_or_create(
                name=data['name'],
                defaults={**data, 'department': department, 'is_available': True, 'is_proposed': False},
            )

    for index, (name, details) in enumerate(PROPOSED, start=1):
        Service.objects.update_or_create(
            name=name,
            defaults={
                'description': 'Additional service option for future consideration.',
                'details': details,
                'sort_order': 20 + index,
                'is_available': True,
                'is_proposed': True,
            },
        )


class Migration(migrations.Migration):
    dependencies = [
        ('services', '0002_alter_service_options_service_details_and_more'),
        ('departments', '0002_seed_initial_catalog'),
    ]

    operations = [migrations.RunPython(populate_catalog, migrations.RunPython.noop)]
