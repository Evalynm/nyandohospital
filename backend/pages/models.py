from django.db import models


class CareerOpportunity(models.Model):
    class OpportunityType(models.TextChoices):
        JOB = 'job', 'Job'
        INTERNSHIP = 'internship', 'Internship'
        ATTACHMENT = 'attachment', 'Student attachment'

    title = models.CharField(max_length=180)
    opportunity_type = models.CharField(max_length=16, choices=OpportunityType.choices)
    department = models.CharField(max_length=120, blank=True)
    location = models.CharField(max_length=120, blank=True, default='Nyando, Kenya')
    summary = models.CharField(max_length=280)
    description = models.TextField(blank=True, help_text='Describe the role or placement and its responsibilities.')
    requirements = models.TextField(blank=True, help_text='Enter one requirement per line.')
    application_deadline = models.DateField(null=True, blank=True)
    is_published = models.BooleanField(default=False, help_text='Only published opportunities appear on the website.')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at', 'title']
        verbose_name_plural = 'career opportunities'

    def __str__(self):
        return f'{self.get_opportunity_type_display()}: {self.title}'
