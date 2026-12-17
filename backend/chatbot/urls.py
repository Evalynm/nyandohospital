from django.urls import path
from . import api

urlpatterns = [
    path('message/', api.chat_message, name='chat-message'),
    path('booking/options/', api.booking_options, name='chat-booking-options'),
    path('booking/availability/', api.booking_availability, name='chat-booking-availability'),
    path('booking/', api.create_chat_booking, name='chat-booking-create'),
]
