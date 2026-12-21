from django.contrib import admin
from django.urls import include, path
from pages.views import home, health_check, content_page, mother_baby_care, dental_care, newsletter_subscribe
from pages.views import service_detail

admin.site.site_header = 'Nyando Hospital Administration'
admin.site.site_title = 'Nyando Hospital Admin'
admin.site.index_title = 'Clinic management'

urlpatterns = [
    path('portal/', include('accounts.urls')),
    path('portal/insurance/', include('insurance.urls')),
    path('api/chat/', include('chatbot.urls')),
    path('admin/', admin.site.urls),
    path('health/', health_check, name='health-check'),
    path('newsletter/subscribe/', newsletter_subscribe, name='newsletter-subscribe'),
    path('services/<slug:service_slug>/', service_detail, name='service-detail'),
    path('about/', content_page, {'page': 'about'}, name='about'),
    path('services/', content_page, {'page': 'services'}, name='services'),
    path('doctors/', content_page, {'page': 'doctors'}, name='doctors'),
    path('community/', content_page, {'page': 'community'}, name='community'),
    path('contact/', content_page, {'page': 'contact'}, name='contact'),
    path('careers/', content_page, {'page': 'careers'}, name='careers'),
    path('mother-baby-care/', mother_baby_care, name='mother-baby-care'),
    path('dental-care/', dental_care, name='dental-care'),
    path('', home, name='home'),
]
