from django.db import models
from django.utils.text import slugify


class Service(models.Model):
    name = models.CharField(max_length=140, unique=True)
    slug = models.SlugField(max_length=180, unique=True, blank=True)
    image_path = models.CharField(
        max_length=200, blank=True, default='',
        help_text='Path under frontend static files, for example images/outpatient-consultation.jpg',
    )
    department = models.ForeignKey(
        'departments.Department', on_delete=models.SET_NULL,
        related_name='services', null=True, blank=True
    )
    description = models.TextField(blank=True)
    details = models.TextField(blank=True, help_text='Enter one service detail per line.')
    fee_kes = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    is_available = models.BooleanField(default=True)
    is_proposed = models.BooleanField(default=False, help_text='Suggested service for future consideration.')
    sort_order = models.PositiveSmallIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['sort_order', 'name']

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            base_slug = slugify(self.name) or 'service'
            candidate = base_slug
            suffix = 2
            while Service.objects.filter(slug=candidate).exclude(pk=self.pk).exists():
                candidate = f'{base_slug}-{suffix}'
                suffix += 1
            self.slug = candidate
        super().save(*args, **kwargs)
