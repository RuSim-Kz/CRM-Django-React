from django.db.models.signals import post_save
from django.dispatch import receiver
from channels.layers import get_channel_layer
from asgiref.sync import async_to_sync
from .models import WhatsAppAccount
import json

channel_layer = get_channel_layer()

@receiver(post_save, sender=WhatsAppAccount)
def whatsapp_account_updated(sender, instance, created, **kwargs):
    # Отправляем QR-код в канал для конкретного номера телефона
    async_to_sync(channel_layer.group_send)(
        f"whatsapp_{instance.phone_number}",
        {
            "type": "whatsapp_message",
            "action": "status",
            "phone_number": instance.phone_number,
            "is_connected": instance.is_connected,
            "qr_code": instance.qr_code,
        },
    )
    
    # Также отправляем в общий канал WhatsApp
    async_to_sync(channel_layer.group_send)(
        "whatsapp",
        {
            "type": "whatsapp_message",
            "action": "status",
            "phone_number": instance.phone_number,
            "is_connected": instance.is_connected,
            "has_qr_code": bool(instance.qr_code),
        },
    ) 