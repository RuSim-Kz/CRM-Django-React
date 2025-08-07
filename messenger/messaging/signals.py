from django.db.models.signals import post_save
from django.dispatch import receiver
from channels.layers import get_channel_layer
from asgiref.sync import async_to_sync
from .models import Chat, Message, PinChat, VKChat, VKMessage, VKAttachment, VKIntegration
from accounts.models import WhatsAppAccount, AvitoAccount
from management.models import AccountAccess
from django.contrib.auth import get_user_model

User = get_user_model()

channel_layer = get_channel_layer()
def get_admin_user_ids():
    return User.objects.filter(role='admin').values_list("id", flat=True)


@receiver(post_save, sender=Message)
def message_created(sender, instance, created, **kwargs):
    if not created:
        return
    print(f"[signal:message_created] Message created: {instance}")
    try:
        chat = instance.chat
        if chat.platform == 'whatsapp':
            wa = WhatsAppAccount.objects.filter(phone_number=chat.user_id).first()
            if not wa or not wa.is_connected:
                print(f"[signal:message_created] WhatsApp account not connected: {chat.user_id}")
                return
        if chat.platform == 'avito':
            av = AvitoAccount.objects.filter(user_id=chat.user_id).first()
            if not av:
                print(f"[signal:message_created] Avito account not found: {chat.user_id}")
                return
        # WebSocket отправка как раньше
        users = set(AccountAccess.objects.filter(account_user_id=chat.user_id, account_platform=chat.platform).values_list("user_id", flat=True))
        users.update(get_admin_user_ids())
        sender_obj = instance.sender
        sender_data = None
        if sender_obj:
            sender_data = {"firstname": sender_obj.firstname, "lastname": sender_obj.lastname}
        replied_message = instance.replied_message
        repl = {}
        if replied_message:
            repl["message_id"] = replied_message.message_id
            repl["from_me"] = replied_message.from_me
            repl["text_content"] = replied_message.text_content
        atts = []
        if instance.media_url:
            atts.append({'type': instance.message_type, 'media_url': instance.media_url, 'vk_attachment_id': '', 'extra': {}})
        for user_id in users:
            async_to_sync(channel_layer.group_send)(
                f"user_{user_id}",
                {
                    "type": "chat_message",
                    "event": "new_message",
                    "message": {
                        "chat_id": chat.chat_id,
                        "text_content": instance.text_content,
                        "media_url": instance.media_url,
                        "platform": chat.platform,
                        "created_at": instance.created_at.isoformat(),
                        "message_type": instance.message_type,
                        "message_id": instance.message_id,
                        "from_me": instance.from_me,
                        "chat_name": chat.name,
                        "is_read": instance.is_read,
                        "sender": sender_data,
                        "is_edit": instance.is_edit,
                        "is_deleted" : instance.is_deleted,
                        "replied_message" : repl if repl else None,
                        "attachments": atts,
                    },
                },
            )
        print(f"[signal:message_created] WebSocket sent for chat_id={chat.chat_id}")
    except Exception as e:
        print(f"[signal:message_created] ERROR: {e}")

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

# Новый сигнал: если VKAttachment обновился и появился url, отправлять edit_message для VKMessage
@receiver(post_save, sender=VKAttachment)
def vk_attachment_updated(sender, instance, created, **kwargs):
    if not created and instance.type == 'photo' and instance.url:
        # Найти все сообщения, где это вложение
        for msg in instance.vkmessage_set.all():
            users = set(User.objects.filter(role='admin').values_list("id", flat=True))
            if msg.chat.assigned_manager_id:
                users.add(msg.chat.assigned_manager_id)
            atts = []
            for att in msg.attachments.all():
                url = att.url
                if not url and att.vk_attachment_id:
                    url = f"https://vk.com/photo{att.vk_attachment_id}"
                atts.append({
                    'type': att.type,
                    'media_url': url,
                    'vk_attachment_id': att.vk_attachment_id,
                    'extra': att.extra,
                })
            is_read = True if msg.is_outgoing else False
            for user_id in users:
                async_to_sync(channel_layer.group_send)(
                    f"user_{user_id}",
                    {
                        "type": "chat_message",
                        "event": "edit_message",
                        "message": {
                            "chat_id": msg.chat.chat_id,
                            "text_content": msg.text,
                            "platform": "vk",
                            "created_at": msg.created_at.isoformat(),
                            "message_id": msg.vk_message_id,
                            "from_me": msg.is_outgoing,
                            "chat_name": msg.chat.title or f"VK Chat {msg.chat.chat_id}",
                            "is_read": is_read,
                            "sender": {
                                "name": msg.sender_name,
                                "screen_name": msg.sender_screen_name,
                                "firstname": msg.sender_name.split()[0] if msg.sender_name else None,
                                "lastname": ' '.join(msg.sender_name.split()[1:]) if msg.sender_name and len(msg.sender_name.split()) > 1 else None
                            },
                            "is_edit": False,
                            "is_deleted": False,
                            "replied_message": None,
                            "attachments": atts,
                        },
                },
            )

@receiver(post_save, sender=VKMessage)
def vk_message_created(sender, instance, created, **kwargs):
    if not created:
        return
    # Только для входящих сообщений (исходящие уже отправляются в vk_send_message)
    if instance.is_outgoing:
        return
    print(f"[signal:vk_message_created] VKMessage created: {instance}")
    try:
        chat = instance.chat
        if not chat or not instance:
            print(f"[signal:vk_message_created] No chat or instance")
            return
        User = get_user_model()
        channel_layer = get_channel_layer()
        users = set(User.objects.filter(role='admin').values_list('id', flat=True))
        if chat.assigned_manager_id:
            users.add(chat.assigned_manager_id)
        atts = []
        for att in instance.attachments.all():
            url = att.url
            if not url and att.vk_attachment_id:
                url = f"https://vk.com/photo{att.vk_attachment_id}"
            atts.append({'type': att.type, 'media_url': url, 'vk_attachment_id': att.vk_attachment_id, 'extra': att.extra})
        is_read = True if instance.is_outgoing else False
        for user_id in users:
            async_to_sync(channel_layer.group_send)(
                f"user_{user_id}",
                {
                    "type": "chat_message",
                    "event": "new_message",
                    "message": {
                        "chat_id": chat.chat_id,
                        "group_id": chat.group_id,
                        "text_content": instance.text,
                        "platform": "vk",
                        "created_at": instance.created_at.isoformat(),
                        "message_id": instance.vk_message_id,
                        "from_me": instance.is_outgoing,
                        "chat_name": chat.title or f"VK Chat {chat.chat_id}",
                        "is_read": is_read,
                        "sender": {
                            "name": instance.sender_name,
                            "screen_name": instance.sender_screen_name
                        },
                        "is_edit": False,
                        "is_deleted": False,
                        "replied_message": None,
                        "attachments": atts,
                    },
                },
            )
        print(f"[signal:vk_message_created] WebSocket sent for VK chat_id={chat.chat_id}, group_id={chat.group_id}")
    except Exception as e:
        print(f"[signal:vk_message_created] ERROR: {e}")
