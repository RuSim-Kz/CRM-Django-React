from django.urls import path
from .consumers import WhatsAppConsumer
from django.urls import re_path

websocket_urlpatterns = [
    re_path(r'ws/whatsapp/(?P<phone_number>\w+)/$', WhatsAppConsumer.as_asgi()),
    re_path(r'ws/whatsapp/$', WhatsAppConsumer.as_asgi()),
]