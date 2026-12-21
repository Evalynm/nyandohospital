from django.db import models


class Doctor(models.Model):
    first_name = models.CharField(max_length=80)
    last_name = models.CharField(max_length=80)
    specialty = models.CharField(max_length=120)
    qualifications = models.CharField(max_length=180, blank=True)
    availability = models.CharField(max_length=120, blank=True, default='By appointment')
    department = models.ForeignKey(
        'departments.Department', on_delete=models.PROTECT, related_name='doctors'
    )
    phone = models.CharField(max_length=30, blank=True)
    email = models.EmailField(blank=True)
    photo_url = models.URLField(blank=True, help_text='Optional public image URL for the website profile.')
    bio = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['last_name', 'first_name']

    def __str__(self):
        return f'Dr. {self.first_name} {self.last_name}'
