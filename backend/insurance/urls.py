from django.urls import path

from . import views

urlpatterns = [
    path('update/', views.update_patient_insurance, name='insurance-update'),
    path('cards/<int:insurance_id>/', views.insurance_card_file, name='insurance-card-file'),
]
