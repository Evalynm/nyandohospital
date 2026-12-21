import sqlite3
from datetime import datetime, timezone as datetime_timezone
from pathlib import Path

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils.dateparse import parse_date, parse_datetime

from accounts.models import Notification, PatientProfile
from appointments.models import Appointment
from departments.models import Department
from doctors.models import Doctor
from patients.models import Patient
from services.models import Service


class Command(BaseCommand):
    help = 'Import patient portal accounts and their appointment history from the old local SQLite database.'

    def add_arguments(self, parser):
        parser.add_argument('--apply', action='store_true', help='Write the imported patient data to the configured database.')

    def handle(self, *args, **options):
        source = Path(__file__).resolve().parents[3] / 'db.sqlite3'
        if not source.is_file():
            raise CommandError(f'Legacy SQLite database not found: {source}')

        source_db = sqlite3.connect(source)
        source_db.row_factory = sqlite3.Row
        try:
            profiles = source_db.execute(
                '''SELECT u.*, pp.gender AS profile_gender, pp.patient_id AS legacy_patient_id,
                          p.first_name AS patient_first_name,
                          p.last_name AS patient_last_name, p.date_of_birth AS patient_date_of_birth,
                          p.phone AS patient_phone, p.email AS patient_email
                   FROM accounts_patientprofile pp
                   JOIN auth_user u ON u.id = pp.user_id
                   JOIN patients_patient p ON p.id = pp.patient_id
                   WHERE u.is_superuser = 0'''
            ).fetchall()
            if not options['apply']:
                self.stdout.write(
                    f'Found {len(profiles)} legacy patient account(s). Run again with --apply to import them into the configured database.'
                )
                return

            user_model = get_user_model()
            imported_accounts = imported_appointments = imported_notifications = 0
            with transaction.atomic():
                for legacy in profiles:
                    username = legacy['username']
                    email = legacy['email'] or ''
                    existing = user_model.objects.filter(username__iexact=username).first()
                    if not existing and email:
                        existing = user_model.objects.filter(email__iexact=email).first()
                    if existing:
                        self.stdout.write('Skipped a legacy patient account already present in the configured database.')
                        continue

                    user = user_model(
                        username=username,
                        email=email,
                        password=legacy['password'],
                        first_name=legacy['first_name'],
                        last_name=legacy['last_name'],
                        is_staff=False,
                        is_active=bool(legacy['is_active']),
                        is_superuser=False,
                        last_login=self._datetime(legacy['last_login']),
                        date_joined=self._datetime(legacy['date_joined']) or datetime.now(datetime_timezone.utc),
                    )
                    user.save()

                    patient_email = legacy['patient_email'] or ''
                    patient = Patient.objects.filter(email__iexact=patient_email).first() if patient_email else None
                    if patient is None:
                        patient = Patient.objects.create(
                            first_name=legacy['patient_first_name'],
                            last_name=legacy['patient_last_name'],
                            date_of_birth=parse_date(legacy['patient_date_of_birth']) if legacy['patient_date_of_birth'] else None,
                            phone=legacy['patient_phone'],
                            email=patient_email,
                        )
                    elif PatientProfile.objects.filter(patient=patient).exists():
                        patient = Patient.objects.create(
                            first_name=legacy['patient_first_name'],
                            last_name=legacy['patient_last_name'],
                            date_of_birth=parse_date(legacy['patient_date_of_birth']) if legacy['patient_date_of_birth'] else None,
                            phone=legacy['patient_phone'],
                            email=patient_email,
                        )
                    profile = PatientProfile.objects.create(
                        user=user, patient=patient, gender=legacy['profile_gender'] or '',
                    )
                    imported_accounts += 1

                    legacy_appointments = source_db.execute(
                        'SELECT * FROM appointments_appointment WHERE patient_id = ?', (legacy['legacy_patient_id'],)
                    ).fetchall()
                    to_create = []
                    for old_appointment in legacy_appointments:
                        reference = old_appointment['reference']
                        if reference and Appointment.objects.filter(reference=reference).exists():
                            continue
                        department = self._department(source_db, old_appointment['department_id'])
                        doctor = self._doctor(source_db, old_appointment['doctor_id'], department)
                        service = self._service(source_db, old_appointment['service_id'])
                        to_create.append(Appointment(
                            reference=reference or '', patient=patient, doctor=doctor,
                            department=department, service=service,
                            scheduled_for=self._datetime(old_appointment['scheduled_for']),
                            status=old_appointment['status'], reason=old_appointment['reason'] or '',
                            is_maternity=bool(old_appointment['is_maternity']),
                            mother_full_name=old_appointment['mother_full_name'] or '',
                            mother_phone=old_appointment['mother_phone'] or '',
                            mother_email=old_appointment['mother_email'] or '',
                            mother_date_of_birth=parse_date(old_appointment['mother_date_of_birth']) if old_appointment['mother_date_of_birth'] else None,
                            pregnancy_trimester=old_appointment['pregnancy_trimester'] or '',
                            expected_delivery_date=parse_date(old_appointment['expected_delivery_date']) if old_appointment['expected_delivery_date'] else None,
                        ))
                    if to_create:
                        created_appointments = Appointment.objects.bulk_create(to_create)
                        imported_appointments += len(created_appointments)

                    old_notifications = source_db.execute(
                        'SELECT * FROM accounts_notification WHERE user_id = ?', (legacy['id'],)
                    ).fetchall()
                    notifications = []
                    for old_notification in old_notifications:
                        appointment = None
                        if old_notification['appointment_id']:
                            old_ref = source_db.execute(
                                'SELECT reference FROM appointments_appointment WHERE id = ?',
                                (old_notification['appointment_id'],),
                            ).fetchone()
                            if old_ref and old_ref['reference']:
                                appointment = Appointment.objects.filter(reference=old_ref['reference']).first()
                        notifications.append(Notification(
                            user=user, appointment=appointment, title=old_notification['title'],
                            message=old_notification['message'], is_read=bool(old_notification['is_read']),
                        ))
                    if notifications:
                        Notification.objects.bulk_create(notifications)
                        imported_notifications += len(notifications)

            self.stdout.write(self.style.SUCCESS(
                f'Imported {imported_accounts} patient account(s), {imported_appointments} appointment(s), '
                f'and {imported_notifications} notification(s). Patient passwords were preserved as password hashes.'
            ))
        finally:
            source_db.close()

    @staticmethod
    def _datetime(value):
        if not value:
            return None
        result = parse_datetime(value)
        if result and result.tzinfo is None:
            result = result.replace(tzinfo=datetime_timezone.utc)
        return result

    @staticmethod
    def _department(source_db, old_id):
        if not old_id:
            return None
        old = source_db.execute('SELECT name FROM departments_department WHERE id = ?', (old_id,)).fetchone()
        return Department.objects.filter(name__iexact=old['name']).first() if old else None

    @staticmethod
    def _doctor(source_db, old_id, department):
        if not old_id:
            return None
        old = source_db.execute('SELECT first_name,last_name FROM doctors_doctor WHERE id = ?', (old_id,)).fetchone()
        if not old:
            return None
        query = Doctor.objects.filter(first_name__iexact=old['first_name'], last_name__iexact=old['last_name'])
        if department:
            query = query.filter(department=department)
        return query.first()

    @staticmethod
    def _service(source_db, old_id):
        if not old_id:
            return None
        old = source_db.execute('SELECT slug,name FROM services_service WHERE id = ?', (old_id,)).fetchone()
        if not old:
            return None
        query = Service.objects.filter(slug=old['slug']) if old['slug'] else Service.objects.none()
        service = query.first()
        return service or Service.objects.filter(name__iexact=old['name']).first()
