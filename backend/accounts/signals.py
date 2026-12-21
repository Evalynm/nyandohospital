from django.db.models.signals import post_save, pre_save
from django.dispatch import receiver

from appointments.models import Appointment
from .models import Notification, PatientProfile


@receiver(pre_save, sender=Appointment)
def remember_appointment_status(sender, instance, **kwargs):
    if instance.pk:
        instance._previous_status = sender.objects.filter(pk=instance.pk).values_list('status', flat=True).first()
    else:
        instance._previous_status = None


@receiver(post_save, sender=Appointment)
def notify_patient_of_appointment_change(sender, instance, created, **kwargs):
    if created:
        title = 'Appointment request received'
        message = 'Your appointment request has been added to your account.'
    elif getattr(instance, '_previous_status', None) != instance.status:
        if instance.status == Appointment.Status.CONFIRMED:
            title = 'Your appointment has been approved'
            when = instance.scheduled_for.strftime('%A, %d %B at %I:%M %p')
            message = f'Your appointment request {instance.reference} has been approved for {when}. Sign in to your patient portal to view the details.'
        else:
            title = 'Appointment status updated'
            message = f'Your appointment {instance.reference} is now {instance.get_status_display()}.'
    else:
        return

    profile = PatientProfile.objects.select_related('user').filter(patient=instance.patient).first()
    if profile:
        Notification.objects.create(user=profile.user, appointment=instance, title=title, message=message)
