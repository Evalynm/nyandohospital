from .models import SiteContact
from insurance.models import InsuranceProvider


def site_contact(request):
    details = SiteContact.objects.filter(pk=1).first()
    if details is None:
        details = SiteContact(phone='+254 700 000 000', email='info@nyandohospital.co.ke')
    return {
        'site_contact': details,
        'accepted_insurance_providers': InsuranceProvider.objects.filter(is_active=True),
    }
