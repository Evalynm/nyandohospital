from django.db import migrations, models


class Migration(migrations.Migration):
    initial = True

    dependencies = []

    operations = [
        migrations.CreateModel(
            name='CareerOpportunity',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('title', models.CharField(max_length=180)),
                ('opportunity_type', models.CharField(choices=[('job', 'Job'), ('internship', 'Internship'), ('attachment', 'Student attachment')], max_length=16)),
                ('department', models.CharField(blank=True, max_length=120)),
                ('location', models.CharField(blank=True, default='Nyando, Kenya', max_length=120)),
                ('summary', models.CharField(max_length=280)),
                ('description', models.TextField(blank=True, help_text='Describe the role or placement and its responsibilities.')),
                ('requirements', models.TextField(blank=True, help_text='Enter one requirement per line.')),
                ('application_deadline', models.DateField(blank=True, null=True)),
                ('is_published', models.BooleanField(default=False, help_text='Only published opportunities appear on the website.')),
                ('created_at', models.DateTimeField(auto_now_add=True)),
            ],
            options={
                'verbose_name_plural': 'career opportunities',
                'ordering': ['-created_at', 'title'],
            },
        ),
    ]
