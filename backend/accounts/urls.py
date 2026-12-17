from django.contrib.auth import views as auth_views
from django.urls import path

from . import views

urlpatterns = [
    path('register/', views.portal_register, name='portal-register'),
    path('login/', views.PortalLoginView.as_view(), name='portal-login'),
    path('logout/', auth_views.LogoutView.as_view(), name='portal-logout'),
    path('', views.portal_dashboard, name='portal-dashboard'),
    path('patient/', views.patient_dashboard, name='patient-dashboard'),
    path('patient/appointments/', views.appointment_tracking, name='appointment-tracking'),
    path('patient/appointments/new/', views.appointment_create, name='appointment-create'),
    path('patient/appointments/<str:reference>/manage/', views.appointment_manage, name='appointment-manage'),
    path('staff/', views.staff_dashboard, name='staff-dashboard'),
    path('staff/appointments/<str:reference>/update/', views.staff_appointment_update, name='staff-appointment-update'),
    path('notifications/<int:notification_id>/read/', views.notification_read, name='notification-read'),
    path('password-reset/', auth_views.PasswordResetView.as_view(template_name='portal/password_reset.html', email_template_name='portal/password_reset_email.html', subject_template_name='portal/password_reset_subject.txt', success_url='/portal/password-reset/done/'), name='password_reset'),
    path('password-reset/done/', auth_views.PasswordResetDoneView.as_view(template_name='portal/password_reset_done.html'), name='password_reset_done'),
    path('reset/<uidb64>/<token>/', auth_views.PasswordResetConfirmView.as_view(template_name='portal/password_reset_confirm.html', success_url='/portal/reset/complete/'), name='password_reset_confirm'),
    path('reset/complete/', auth_views.PasswordResetCompleteView.as_view(template_name='portal/password_reset_complete.html'), name='password_reset_complete'),
]
