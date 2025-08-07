from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
import json
from .tasks import process_avito_webhook_data, fetch_vk_photo_url, send_vk_message_ws_async
from .models import Message, Chat, PinChat, VKChat, VKMessage, VKAttachment, VKIntegration
from accounts.models import AvitoAccount, WhatsAppAccount
import requests
from channels.layers import get_channel_layer
from asgiref.sync import async_to_sync
from django.utils.timezone import datetime
from django.views.generic import View
from django.http import HttpResponse
from django.conf import settings
import os
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status, parsers
from rest_framework.permissions import IsAuthenticated, AllowAny
from django.db.models import Q, OuterRef, Subquery, TextField, DateTimeField, BooleanField
from urllib.parse import unquote
import base64
from io import BytesIO
from .serializers import MessageSerializer, ChatSerializer
import subprocess
import tempfile
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.contrib.auth import get_user_model
import time
import logging
from django.views.decorators.http import require_POST
from django.core.files.storage import default_storage
from django.core.files.base import ContentFile
import uuid
from rest_framework.pagination import LimitOffsetPagination
from rest_framework.decorators import api_view, permission_classes
from management.models import User
from kombu.exceptions import OperationalError

VK_CONFIRMATION_CODE = 'f91ca531'  # <-- сюда вставьте ваш confirmation_code из настроек группы VK

@csrf_exempt
def avito_webhook(request):
    print(f"Получен запрос от Авито. Метод: {request.method}")
    print(f"Заголовки запроса: {request.headers}")
    
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            print(f"Получен вебхук от Авито: {data}")
            print("Отправляем данные в Celery task...")
            for i in range(10):
                try:
                    process_avito_webhook_data.delay(data)
                    print("Данные успешно отправлены в Celery task")
                    break
                except OperationalError:
                    print(f"Celery недоступен, попытка {i+1}/10. Повтор через 2 секунды...")
                    time.sleep(2)
            else:
                print("Не удалось отправить задачу в Celery после 10 попыток!")
            return JsonResponse({'ok': 'true'}, status=200)
        except json.JSONDecodeError as e:
            print(f"Ошибка декодирования JSON в вебхуке: {e}")
            print(f"Полученные данные: {request.body}")
            return JsonResponse({'ok': 'true'}, status=200)
    else:
        print(f"Получен не POST запрос: {request.method}")
        return JsonResponse({'ok': 'true'}, status=200)

def chat_messages(request, chat_id, user_id, platform):
    logger = logging.getLogger("chat_messages_debug")
    logger.warning(f"Запрошено: chat_id={chat_id}, user_id={user_id}, platform={platform}")
    try:
        offset = int(request.GET.get('offset', 0))
        limit = int(request.GET.get('limit', 50))
        if platform == 'vk':
            from .models import VKChat, VKMessage
            try:
                chat = VKChat.objects.get(chat_id=chat_id, group_id=user_id)
            except VKChat.DoesNotExist:
                logger.warning(f"VKChat не найден: chat_id={chat_id}, group_id={user_id}")
                return JsonResponse([], safe=False)  # Возвращаем пустой массив, если чата нет
            messages = chat.messages.order_by("created_at")[offset:offset+limit]
            seen_vk_ids = set()
            serialized = []
            for msg in messages:
                if hasattr(msg, 'vk_message_id') and msg.vk_message_id:
                    if msg.vk_message_id in seen_vk_ids:
                        continue
                    seen_vk_ids.add(msg.vk_message_id)
                # attachments
                atts = []
                for att in msg.attachments.all():
                    atts.append({
                        'type': att.type,
                        'media_url': att.url,
                        'vk_attachment_id': att.vk_attachment_id,
                        'extra': att.extra,
                    })
                # определяем тип сообщения (text, image, audio, file)
                main_type = 'text'
                main_media_url = None
                if atts:
                    if atts[0]['type'] == 'photo':
                        main_type = 'image'
                        main_media_url = atts[0]['media_url']
                    elif atts[0]['type'] == 'audio':
                        main_type = 'audio'
                        main_media_url = atts[0]['media_url']
                    elif atts[0]['type'] == 'doc':
                        main_type = 'file'
                        main_media_url = atts[0]['media_url']
                sender_data = None
                if not (msg.sender_name or msg.sender_screen_name) and msg.sender_id:
                    prev_msg = VKMessage.objects.filter(chat=chat, sender_id=msg.sender_id).exclude(id=msg.id).exclude(sender_name__isnull=True).exclude(sender_name='').order_by('-created_at').first()
                    if prev_msg:
                        msg.sender_name = prev_msg.sender_name
                        msg.sender_screen_name = prev_msg.sender_screen_name
                if msg.sender_name or msg.sender_screen_name:
                    sender_data = {
                        'name': msg.sender_name,
                        'screen_name': msg.sender_screen_name,
                        'firstname': msg.sender_name.split()[0] if msg.sender_name else None,
                        'lastname': ' '.join(msg.sender_name.split()[1:]) if msg.sender_name and len(msg.sender_name.split()) > 1 else None
                    }
                serialized.append({
                    'id': msg.id,
                    'message_id': msg.vk_message_id,
                    'from_me': msg.is_outgoing,
                    'created_at': msg.created_at,
                    'message_type': main_type,
                    'text_content': msg.text,
                    'media_url': main_media_url,
                    'attachments': atts,
                    'is_read': msg.is_read,
                    'sender': sender_data,
                    'is_edit': False,
                    'is_deleted': False,
                    'replied_message': None
                })
            logger.warning(f"VKChat найден: chat_id={chat_id}, group_id={user_id}, platform=vk")
            return JsonResponse({
                "messages": serialized,
                "offset": offset,
                "limit": limit,
                "totalCount": chat.messages.count()
            })
        else:
            chat = None
            # 1. Пробуем найти по chat_id+user_id+platform
            try:
                chat = Chat.objects.get(chat_id=chat_id, user_id=user_id, platform=platform)
                logger.warning(f"Chat найден по chat_id+user_id+platform: {chat_id}, {user_id}, {platform}")
            except Chat.DoesNotExist:
                # 2. Пробуем найти по chat_id+platform (без user_id)
                chat = Chat.objects.filter(chat_id=chat_id, platform=platform).first()
                if chat:
                    logger.warning(f"Chat найден по chat_id+platform: {chat_id}, {platform}")
            # 3. Если не найдено — ищем по вхождению base_chat_id в chat_id среди всех чатов этой платформы (без user_id)
            if not chat:
                base_chat_id = chat_id
                if chat_id.startswith('u2u-') or chat_id.startswith('u2i-'):
                    base_chat_id = chat_id.split('-', 1)[1]
                debug_matches = []
                for c in Chat.objects.filter(platform=platform):
                    debug_matches.append({"db_chat_id": c.chat_id, "base_chat_id": base_chat_id, "match": base_chat_id.lower() in c.chat_id.lower()})
                    if base_chat_id.lower() in c.chat_id.lower():
                        chat = c
                        break
                if not chat:
                    all_chats = list(Chat.objects.filter(platform=platform).values('chat_id','name'))
                    logger.warning(f"DEBUG base_chat_id: {base_chat_id}, сравнения: {debug_matches}")
                    return JsonResponse([], safe=False)  # Возвращаем пустой массив, если чата нет
            messages = Message.objects.filter(chat=chat).order_by("created_at")[offset:offset+limit]
            serialized = MessageSerializer(messages, many=True)
            return JsonResponse({
                "messages": serialized.data,
                "offset": offset,
                "limit": limit,
                "totalCount": Message.objects.filter(chat=chat).count()
            })
    except (Chat.DoesNotExist, VKChat.DoesNotExist):
        logger.warning(f"Чат не найден (исключение): chat_id={chat_id}, user_id={user_id}, platform={platform}")
        return JsonResponse([], safe=False)  # Возвращаем пустой массив, если чата нет

@csrf_exempt
def read_messages(request, chat_id, user_id, platform):
    try:
        chat = Chat.objects.get(chat_id=chat_id, user_id=user_id, platform=platform)
        unread_messages = Message.objects.filter(chat=chat, is_read=False)
        unread_messages.update(is_read=True)
        return JsonResponse({"status": "ok", "updated_count": unread_messages.count()})
    except Chat.DoesNotExist:
        return JsonResponse({"error": "Чат не найден"}, status=404)
    
class SendMessageView(APIView):
    permission_classes = [IsAuthenticated]
    parser_classes = [parsers.JSONParser, parsers.MultiPartParser]

    def post(self, request):
        user = request.user

        content_type = request.content_type
        try:
            if content_type == 'application/json':
                data = request.data
                return process_text_message(
                    chat_id=data.get("chat_id"),
                    user_id=data.get("user_id"),
                    platform=data.get("platform"),
                    text=data.get("text", ""),
                    sender=user,
                    reply_to=request.data.get("reply_to", None)
                )

            elif content_type.startswith('multipart/form-data'):
                text = unquote(request.data.get("text", ""))
                file = request.FILES.get("file")
                return process_message_with_file(
                    chat_id=request.data.get("chat_id"),
                    user_id=request.data.get("user_id"),
                    platform=request.data.get("platform"),
                    text=text,
                    file=file,
                    sender=user,
                    reply_to=request.data.get("reply_to", None)
                )
            else:
                return Response(
                    {"error": "Unsupported content type"},
                    status=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE
                )

        except Exception as e:
            return Response({"error": str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    

def process_text_message(chat_id, user_id, platform, text, sender, reply_to):
    """Обработка текстового сообщения"""
    print(f"[process_text_message] chat_id={chat_id}, user_id={user_id}, platform={platform}, text={text}")
    if not all([chat_id, user_id, platform]):
        print("[process_text_message] ERROR: Missing required fields")
        return JsonResponse({"error": "Missing required fields"}, status=400)
    try:
        if platform == "avito":
            result = send_message_to_avito(chat_id, user_id, text, sender)
            print(f"[process_text_message] Avito result: {result}")
        elif platform == "whatsapp":
            result = send_message_to_whatsapp(chat_id, user_id, text, file=None, sender=sender, reply_to=reply_to)
            print(f"[process_text_message] WhatsApp result: {result}")
        else:
            print(f"[process_text_message] ERROR: Unsupported platform {platform}")
            return JsonResponse({"error": "Unsupported platform"}, status=400)
        print(f"[process_text_message] SUCCESS: {result}")
        return JsonResponse(result)
    except Exception as e:
        print(f"[process_text_message] ERROR: {e}")
        return JsonResponse({"error": f"Failed to send message to {platform}, {e}"}, status=500)


def process_message_with_file(chat_id, user_id, platform, text, file, sender, reply_to):
    print(f"[process_message_with_file] chat_id={chat_id}, user_id={user_id}, platform={platform}, text={text}, file={file}")
    from django.core.files.base import ContentFile
    from django.core.files.storage import default_storage
    import uuid
    import os
    media_url = None
    if file:
        ext = os.path.splitext(file.name)[1].lower()
        filename = f"uploads/{uuid.uuid4().hex}{ext}"
        file.seek(0)
        saved_path = default_storage.save(filename, ContentFile(file.read()))
        media_url = default_storage.url(saved_path)
    try:
        if platform == "avito":
            result = send_file_to_avito(chat_id, user_id, file, sender)
            print(f"[process_message_with_file] Avito file result: {result}")
            if text:
                result = send_message_to_avito(chat_id, user_id, text, sender)
                print(f"[process_message_with_file] Avito text result: {result}")
            # Сохраняем сообщение с media_url
            chat = Chat.objects.get(chat_id=chat_id, user_id=user_id, platform="avito")
            Message.objects.create(
                message_id=str(uuid.uuid4()),
                chat=chat,
                from_me=True,
                created_at=(
                    datetime.fromtimestamp(data["created"] // 1000)
                    if data["created"] > 10**10 else datetime.fromtimestamp(data["created"])
                ),
                message_type="image" if file else "text",
                text_content=text,
                media_url=media_url,
                sender=sender
            )
            result["media_url"] = media_url
        elif platform == "whatsapp":
            result = send_message_to_whatsapp(chat_id, user_id, text, file, sender, reply_to, media_url=media_url)
            print(f"[process_message_with_file] WhatsApp file result: {result}")
            # Сохраняем сообщение с media_url
            chat = Chat.objects.get(chat_id=chat_id, user_id=user_id, platform="whatsapp")
            Message.objects.create(
                message_id=str(uuid.uuid4()),
                chat=chat,
                from_me=True,
                created_at=(
                    datetime.fromtimestamp(data["created"] // 1000)
                    if data["created"] > 10**10 else datetime.fromtimestamp(data["created"])
                ),
                message_type="image" if file else "text",
                text_content=text,
                media_url=media_url,
                sender=sender
            )
            result["media_url"] = media_url
        else:
            print(f"[process_message_with_file] ERROR: Unsupported platform {platform}")
            return JsonResponse({"error": "Unsupported platform"}, status=400)
        print(f"[process_message_with_file] SUCCESS: {result}")
        return JsonResponse(result)
    except Exception as e:
        print(f"[process_message_with_file] ERROR: {e}")
        return JsonResponse({"error": f"Failed to send message to {platform}, {e}"}, status=500)

def send_message_to_whatsapp(chat_id, user_id, text, file=None, sender=None, reply_to=None, media_url=None):
    """Отправка сообщения в WhatsApp"""
    try:
        whatsapp_account = WhatsAppAccount.objects.get(phone_number=user_id)
        if not whatsapp_account.is_connected:
            return {
                "error": "WhatsApp account is not connected",
                "status": "error"
            }
        message_data = {
            "action": "send_message",
            "clientId": str(user_id),
            "chatId": str(chat_id),
            "text": text,
            "media": [],
            "sender_id": str(sender.id) if sender else None,
            "reply_to" : reply_to
        }
        if file:
            file_base64 = base64.b64encode(file.read()).decode('utf-8')
            message_data["media"] = [{
                "mimeType": file.content_type,
                "data": file_base64,
                "filename": file.name
            }]
            if media_url:
                message_data["media_url"] = media_url
        channel_layer = get_channel_layer()
        async_to_sync(channel_layer.group_send)(
            "whatsapp",
            {
                "type": "send_whatsapp_message",
                "message": message_data
            }
        )
        return {"status": "success", "media_url": media_url}
    except WhatsAppAccount.DoesNotExist:
        return {
            "error": "WhatsApp account not found",
            "status": "error"
        }
    except Chat.DoesNotExist:
        return {
            "error": "Chat not found",
            "status": "error"
        }
    except Exception as e:
        return {
            "error": str(e),
            "status": "error"
        }
    

def send_message_to_avito(chat_id, user_id, text, sender):
    """Отправка сообщения в Avito API"""
    url = f"https://api.avito.ru/messenger/v1/accounts/{user_id}/chats/{chat_id}/messages"
    avito_account = AvitoAccount.objects.get(user_id=user_id)
    access_token = avito_account.access_token
    headers = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json",
    }
    payload = {
        "message": {"text": text},
        "type": "text",
    }

    response = requests.post(url, json=payload, headers=headers)
    if response.status_code == 200:
        data = response.json() 
        print(data)
        chat = Chat.objects.get(
            chat_id=chat_id,
            user_id=user_id,
            platform="avito"
        )

        Message.objects.create(
            message_id=data["id"], 
            chat=chat,
            from_me=True,
            created_at=(
                datetime.fromtimestamp(data["created"] // 1000)
                if data["created"] > 10**10 else datetime.fromtimestamp(data["created"])
            ),
            message_type="text",
            text_content=data["content"]["text"],
            sender=sender
        )

        return {"status": "success", "message_id": data["id"]}

    return {"error": "Failed to send message", "details": response.json()}

def send_file_to_avito(chat_id, user_id, file, sender):
    """Отправка файла в Avito API"""
    url = f"https://api.avito.ru/messenger/v1/accounts/{user_id}/uploadImages"
    try:
        avito_account = AvitoAccount.objects.get(user_id=user_id)
        access_token = avito_account.access_token
        headers = {
            "Authorization": f"Bearer {access_token}"
        }
        file_data = file.read()
        file_like = BytesIO(file_data)
        files = {
            'uploadfile[]': (file.name, file_like.getvalue(), file.content_type)
        }
        response = requests.post(
            url,
            headers=headers,
            files=files
        )
        if response.status_code == 200:
            response_data = response.json()
            image_key = next(iter(response_data.keys()))
            url = f"https://api.avito.ru/messenger/v1/accounts/{user_id}/chats/{chat_id}/messages/image"
            headers = {
                "Authorization": f"Bearer {access_token}",
                "Content-Type": "application/json",
            }
            payload = {
                "image_id": image_key
            }
            response = requests.post(
                url,
                headers=headers,
                json=payload
            )
            if response.status_code == 200:
                data = response.json()
                chat = Chat.objects.get(
                    chat_id=chat_id,
                    user_id=user_id,
                    platform="avito"
                )
                # media_url уже сохранён выше в process_message_with_file
                return {"status": "success"}
        return {"error": "Failed to send file to Avito", "details": response.json()}
    except Exception as e:
        return {"error": str(e)}
        
class FrontendAppView(View):
    def get(self, request):
        try:
            path = os.path.join(settings.BASE_DIR, 'static', 'frontend', 'index.html')
            with open(path, encoding='utf-8') as f:
                return HttpResponse(f.read(), content_type='text/html; charset=utf-8')
        except FileNotFoundError:
            return HttpResponse("Build your frontend first", status=501)

class AvitoWebhookView(APIView):
    permission_classes = [AllowAny]
    
    def post(self, request, format=None):
        try:
            print("Webhook from Avito received")
            response_data = request.data    
            # Обрабатываем запрос асинхронно с помощью Celery
            process_avito_webhook_data.delay(response_data)
            return JsonResponse({"status": "success"})
        except Exception as e:
            return JsonResponse({"status": "error", "message": str(e)}, status=400)

class MessageAPIView(APIView):
    permission_classes = [IsAuthenticated]
    
    def get(self, request, format=None):
        """
        Получить сообщения для указанного чата
        """
        chat_id = request.query_params.get('chat_id')
        limit = int(request.query_params.get('limit', 20))
        offset = int(request.query_params.get('offset', 0))
        
        if not chat_id:
            return Response({"error": "chat_id parameter is required"}, status=status.HTTP_400_BAD_REQUEST)
        
        try:
            chat = Chat.objects.get(chat_id=chat_id)
            messages = Message.objects.filter(chat=chat).order_by('-created_at')[offset:offset+limit]
            
            messages_data = []
            for message in messages:
                message_data = {
                    "id": message.id,
                    "message_id": message.message_id,
                    "from_me": message.from_me,
                    "created_at": message.created_at,
                    "message_type": message.message_type,
                    "text_content": message.text_content,
                    "media_url": message.media_url,  # Просто возвращаем URL как строку
                }
                messages_data.append(message_data)
            
            return Response({
                "chat": {
                    "id": chat.id,
                    "chat_id": chat.chat_id,
                    "name": chat.name,
                    "platform": chat.platform,
                },
                "messages": messages_data,
                "total": Message.objects.filter(chat=chat).count()
            })
        
        except Chat.DoesNotExist:
            return Response({"error": "Chat not found"}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return Response({"error": str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
        
class WhatsAppAccountsView(APIView):
    permission_classes = [IsAuthenticated]
    
    def get(self, request, format=None):
        user = request.user
        if hasattr(user, 'role') and user.role == 'admin':
            accounts = WhatsAppAccount.objects.all()
        else:
            if hasattr(user, 'workplace') and user.workplace:
                accounts = WhatsAppAccount.objects.filter(is_active=True, workplace=user.workplace)
            else:
                accounts = WhatsAppAccount.objects.filter(is_active=True)
        accounts_data = []
        for account in accounts:
            accounts_data.append({
                "id": account.id,
                "phone_number": account.phone_number or '',
                "name": account.name or '',
                "is_active": account.is_active,
                "is_connected": account.is_connected,
                "created_at": account.created_at,
                "updated_at": account.updated_at
            })
        return Response(accounts_data)
    
class PinChatView(APIView):
    permission_classes = [IsAuthenticated]
    
    def post(self, request, *args, **kwargs):
        user = request.user
        chat_id = kwargs.get("chat_id")
        user_id = kwargs.get("user_id")
        platform = kwargs.get("platform")
        group_id = kwargs.get("group_id")
        if platform == "vk":
            # Для VK pin по chat_id+group_id
            from .models import PinVKChat
            PinVKChat.objects.get_or_create(user=user, chat_id=chat_id, group_id=group_id)
            return Response({"result": "success"}, status=status.HTTP_201_CREATED)
        else:
            chat = Chat.objects.filter(chat_id=chat_id, user_id=user_id, platform=platform).first()
            PinChat.objects.get_or_create(user=user, chat=chat)
            return Response({"result": "success"}, status=status.HTTP_201_CREATED)

class UnpinChatView(APIView):
    permission_classes = [IsAuthenticated]
    
    def post(self, request, *args, **kwargs):
        user = request.user
        chat_id = kwargs.get("chat_id")
        user_id = kwargs.get("user_id")
        platform = kwargs.get("platform")
        group_id = kwargs.get("group_id")
        if platform == "vk":
            from .models import PinVKChat
            PinVKChat.objects.filter(user=user, chat_id=chat_id, group_id=group_id).delete()
            return Response({"result": "success"}, status=status.HTTP_200_OK)
        else:
            chat = Chat.objects.filter(chat_id=chat_id, user_id=user_id, platform=platform).first()
            PinChat.objects.filter(user=user, chat=chat).delete()
            return Response({"result": "success"}, status=status.HTTP_200_OK)

class EditMessageView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, *args, **kwargs):
        chat_id = kwargs.get("chat_id")
        user_id = kwargs.get("user_id")
        platform = kwargs.get("platform")   
        message_id = kwargs.get("message_id")
        message_text = request.data.get("message")
        if platform == "whatsapp":
            channel_layer = get_channel_layer()
            async_to_sync(channel_layer.group_send)(
                "whatsapp",
                {
                    "type": "edit_whatsapp_message",
                    "message": {
                        "clientId" : user_id,
                        "chatId" : chat_id,
                        "messageId" : message_id,
                        "text" : message_text
                    }
                }
            )
        return Response({"result" : "success"}, status=status.HTTP_201_CREATED)
    
class UnreadChatView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, *args, **kwargs):
        chat_id = kwargs.get("chat_id")
        user_id = kwargs.get("user_id")
        platform = kwargs.get("platform")      
        user = request.user
        chat = Chat.objects.filter(chat_id=chat_id, user_id = user_id, platform=platform).first()    
        last_message = Message.objects.filter(chat=chat).order_by("-created_at").first()
        Message.objects.filter(pk=last_message.pk).update(is_read=False)
        return Response({"result" : "success"}, status=status.HTTP_200_OK)

@csrf_exempt
def vk_callback(request):
    if request.method != 'POST':
        return JsonResponse({'error': 'Only POST allowed'}, status=405)
    try:
        data = json.loads(request.body)
    except Exception:
        return JsonResponse({'error': 'Invalid JSON'}, status=400)

    if data.get('type') == 'confirmation':
        group_id = str(data.get('group_id'))
        from .models import VKIntegration
        vk_integration = VKIntegration.objects.filter(group_id=group_id).first()
        if vk_integration and vk_integration.confirmation_code:
            return HttpResponse(vk_integration.confirmation_code, content_type='text/plain', status=200)
        return HttpResponse('confirmation_code_not_set', content_type='text/plain', status=404)

    # Все остальные типы игнорируем, чтобы сообщения приходили только через LongPoll
    print('[vk_callback] IGNORED EVENT:', data.get('type'))
    return JsonResponse({'ok': True, 'ignored': True})

@csrf_exempt
def vk_send_message(request):
    if request.method != 'POST':
        return JsonResponse({'error': 'Only POST allowed'}, status=405)
    try:
        data = json.loads(request.body)
    except Exception:
        return JsonResponse({'error': 'Invalid JSON'}, status=400)
    chat_id = data.get('chat_id')
    text = data.get('text', '')
    attachments = data.get('attachments', [])  # список VK attachment_id (например, photo123_456)
    group_id = data.get('group_id')
    user_id = data.get('user_id')  # id менеджера, отправляющего сообщение
    if not chat_id or not group_id or not user_id:
        return JsonResponse({'error': 'chat_id, group_id, user_id required'}, status=400)
    # Получаем VKIntegration для группы
    try:
        vk_integration = VKIntegration.objects.filter(group_id=group_id).first()
        if not vk_integration:
            print(f"VK_SEND_MESSAGE ERROR: No VKIntegration for group_id={group_id}")
            return JsonResponse({'error': 'No VKIntegration for this group'}, status=400)
        access_token = vk_integration.access_token
    except Exception as e:
        import traceback
        print("VK_SEND_MESSAGE ERROR VKIntegration lookup:", e)
        print(traceback.format_exc())
        return JsonResponse({'error': 'VKIntegration lookup error', 'trace': traceback.format_exc()}, status=500)
    
    print(f"VK_SEND_MESSAGE ACCESS_TOKEN: {access_token}")
    # Проверка: разрешены ли сообщения от группы для пользователя
    print(f"VK_IS_MESSAGES_FROM_GROUP_ALLOWED: Проверяю разрешение для group_id={group_id}, user_id={chat_id}, access_token={access_token[:12]}...{access_token[-6:]}")
    is_allowed_params = {
        'group_id': group_id,
        'user_id': chat_id,
        'access_token': access_token,
        'v': '5.199',
    }
    try:
        is_allowed_resp = requests.get('https://api.vk.com/method/messages.isMessagesFromGroupAllowed', params=is_allowed_params)
        is_allowed_json = is_allowed_resp.json()
        print(f"VK_IS_MESSAGES_FROM_GROUP_ALLOWED RESPONSE: {is_allowed_json}")
        if 'response' in is_allowed_json:
            print(f"VK_IS_MESSAGES_FROM_GROUP_ALLOWED: is_allowed = {is_allowed_json['response'].get('is_allowed')}")
        else:
            print(f"VK_IS_MESSAGES_FROM_GROUP_ALLOWED: Ошибка или нет поля response!")
        if 'response' in is_allowed_json and is_allowed_json['response'].get('is_allowed') != 1:
            return JsonResponse({'error': 'Пользователь запретил сообщения от группы VK', 'vk_response': is_allowed_json}, status=403)
    except Exception as e:
        print(f"VK_IS_MESSAGES_FROM_GROUP_ALLOWED: Ошибка запроса: {e}")
    # Диагностика: если peer_id совпадает с group_id, это ошибка!
    if str(chat_id) == str(group_id):
        print(f"VK_SEND_MESSAGE ERROR: peer_id (chat_id) совпадает с group_id! chat_id={chat_id}, group_id={group_id}")
        return JsonResponse({'error': 'peer_id (chat_id) совпадает с group_id! Вместо user_id подставлен group_id.'}, status=400)
    # Дополнительная диагностика: если peer_id по длине и виду совпадает с group_id (например, 9-значный id группы), логируем предупреждение
    if str(chat_id).startswith('2') and len(str(chat_id)) == len(str(group_id)) and str(chat_id) == str(group_id):
        print(f"VK_SEND_MESSAGE WARNING: peer_id (chat_id) выглядит как group_id! chat_id={chat_id}, group_id={group_id}")
        return JsonResponse({'error': 'peer_id (chat_id) выглядит как group_id! Проверьте, что вы отправляете сообщение пользователю, а не группе.'}, status=400)
    # Получаем имя и ник через VK API, если user_id != group_id
    sender_name = None
    sender_screen_name = None
    if user_id and group_id and str(user_id) != str(group_id):
        try:
            resp = requests.get('https://api.vk.com/method/users.get', params={
                'user_ids': user_id,
                'access_token': access_token,
                'v': '5.199',
                'fields': 'screen_name'
            })
            resp_json = resp.json()
            if 'response' in resp_json and resp_json['response']:
                user = resp_json['response'][0]
                sender_name = f"{user.get('first_name','')} {user.get('last_name','')}".strip()
                sender_screen_name = user.get('screen_name')
        except Exception as e:
            print('VK users.get error:', e)
    # --- ДОБАВЛЯЮ ЗАЩИТУ: нельзя отправлять пустое сообщение без текста и вложений ---
    if (not text or text.strip() == '') and not attachments:
        return JsonResponse({'error': 'Нельзя отправить пустое сообщение VK: нет текста и вложений'}, status=400)
    # Формируем параметры запроса
    params = {
        'peer_id': chat_id,
        'random_id': 0,  # можно заменить на uuid4 для уникальности
        'access_token': access_token,
        'v': '5.199',
        'from_group': 1,  # Важно для отправки от имени сообщества
    }
    # Если есть текст — добавляем message
    if text and text.strip():
        params['message'] = text
    # Если есть вложения, но нет текста — VK требует message: ''
    if attachments and (not text or text.strip() == ''):
        params['message'] = ''
    if attachments:
        params['attachment'] = ','.join(attachments)
    # Явно удаляем параметр oauth, если он где-то добавился
    params.pop('oauth', None)
    # Оставляем только нужные ключи
    allowed_keys = {'peer_id', 'random_id', 'access_token', 'v', 'from_group', 'message', 'attachment'}
    params = {k: v for k, v in params.items() if k in allowed_keys}
    # Отправляем запрос к VK API
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/134.0.0.0 YaBrowser/25.4.0.0 Safari/537.36"
    }
    try:
        resp = requests.get('https://api.vk.com/method/messages.send', params=params, headers=headers)
        print(f"VK_SEND_MESSAGE REQUEST PARAMS: {params}")
        print(f"VK_SEND_MESSAGE RESPONSE STATUS: {resp.status_code}")
        print(f"VK_SEND_MESSAGE RESPONSE TEXT: {resp.text}")
        print(f"VK_SEND_MESSAGE HEADERS: {headers}")
        print(f"VK_SEND_MESSAGE COOKIES: {resp.request._cookies if hasattr(resp.request, '_cookies') else 'NO COOKIES'}")
        resp_json = resp.json()
    except Exception as e:
        import traceback
        print("VK_SEND_MESSAGE ERROR VK API request:", e)
        print(traceback.format_exc())
        return JsonResponse({'error': 'VK API response error', 'trace': traceback.format_exc()}, status=502)
    if 'error' in resp_json:
        print(f"VK_SEND_MESSAGE VK API ERROR: {resp_json['error']}")
        return JsonResponse({'error': 'VK API error', 'vk_error': resp_json['error']}, status=502)
    # --- СОХРАНЯЕМ ИСХОДЯЩЕЕ СООБЩЕНИЕ В БАЗЕ ---
    if 'response' in resp_json:
        try:
            chat = VKChat.objects.get(chat_id=chat_id, group_id=group_id)
            vk_message = VKMessage.objects.create(
                chat=chat,
                sender_id=str(user_id),
                text=text,
                vk_message_id=str(resp_json['response']),
                is_outgoing=True,
                created_at=timezone.now(),
                sender_name=sender_name or '',
                sender_screen_name=sender_screen_name or ''
            )
            # --- ДОБАВЛЯЕМ ВЛОЖЕНИЯ ДЛЯ ИСХОДЯЩИХ ---
            atts = []
            for att_id in attachments:
                if att_id.startswith('photo'):
                    try:
                        _, ids = att_id.split('photo')
                        owner_id, photo_id = ids.split('_')
                        get_photo_params = {
                            'access_token': access_token,
                            'v': '5.199',
                            'photos': f'{owner_id}_{photo_id}'
                        }
                        photo_resp = requests.get('https://api.vk.com/method/photos.getById', params=get_photo_params)
                        photo_data = photo_resp.json()
                        url = ''
                        if 'response' in photo_data and photo_data['response']:
                            sizes = photo_data['response'][0].get('sizes', [])
                            if sizes:
                                url = max(sizes, key=lambda s: s.get('width', 0) * s.get('height', 0)).get('url', '')
                                print(f'[VK PHOTO] Получен прямой URL: {url}')
                        if not url:
                            url = f"https://vk.com/photo{owner_id}_{photo_id}"
                            print(f'[VK PHOTO] Только ссылка VK: {url}')
                        # Вместо VKAttachment в базе — просто добавляем в atts для фронта
                        atts.append({
                            'type': 'photo',
                            'media_url': url,
                            'vk_attachment_id': f'{owner_id}_{photo_id}',
                            'extra': photo_data['response'][0] if 'response' in photo_data and photo_data['response'] else {}
                        })
                    except Exception as e:
                        print('Ошибка при обработке исходящего VK photo:', e)
            # --- ОТПРАВКА WEBSOCKET new_message только после attachments ---
            from django.contrib.auth import get_user_model
            User = get_user_model()
            channel_layer = get_channel_layer()
            users = set(User.objects.filter(role='admin').values_list('id', flat=True))
            if chat.assigned_manager_id:
                users.add(chat.assigned_manager_id)
            for user_id in users:
                async_to_sync(channel_layer.group_send)(
                    f"user_{user_id}",
                    {
                        "type": "chat_message",
                        "event": "new_message",
                        "message": {
                            "chat_id": chat.chat_id,
                            "group_id": chat.group_id,
                            "text_content": vk_message.text,
                            "platform": "vk",
                            "created_at": vk_message.created_at.isoformat(),
                            "message_id": vk_message.vk_message_id,
                            "from_me": vk_message.is_outgoing,
                            "chat_name": chat.title or f"VK Chat {chat.chat_id}",
                            "is_read": True,  # Исходящие всегда прочитаны
                            "sender": {
                                "name": sender_name,
                                "screen_name": sender_screen_name,
                                "firstname": sender_name.split()[0] if sender_name else None,
                                "lastname": ' '.join(sender_name.split()[1:]) if sender_name and len(sender_name.split()) > 1 else None
                            },
                            "is_edit": False,
                            "is_deleted": False,
                            "replied_message": None,
                            "attachments": atts,
                        },
                    },
                )
            return JsonResponse({'ok': True, 'message_id': resp_json['response']})
        except Exception as e:
            import traceback
            print("VK_SEND_MESSAGE ERROR saving message:", e)
            print(traceback.format_exc())
            return JsonResponse({'error': 'Error saving message', 'trace': traceback.format_exc()}, status=500)
    return JsonResponse({'error': 'No response from VK API'}, status=502)

@csrf_exempt
def vk_upload_photo(request):
    """Загрузка фото в VK и возврат attachment_id и media_url"""
    if request.method != 'POST':
        return JsonResponse({'error': 'Only POST allowed'}, status=405)
    try:
        file = request.FILES.get('file')
        chat_id = request.POST.get('chat_id')
        group_id = request.POST.get('group_id')
        user_id = request.POST.get('user_id')
        if not file or not chat_id or not group_id or not user_id:
            return JsonResponse({'error': 'file, chat_id, group_id, user_id required'}, status=400)
        # --- ДОБАВЛЯЕМ ПОДДЕРЖКУ PNG ---
        allowed_types = ['image/jpeg', 'image/jpg', 'image/png']
        allowed_exts = ['.jpg', '.jpeg', '.png']
        ext = os.path.splitext(file.name)[1].lower()
        if file.content_type not in allowed_types and ext not in allowed_exts:
            return JsonResponse({'error': 'Only JPG, JPEG, PNG allowed'}, status=400)
        
        # Получаем VKIntegration для группы
        vk_integration = VKIntegration.objects.filter(group_id=group_id).first()
        if not vk_integration:
            return JsonResponse({'error': 'No VKIntegration for this group'}, status=400)
        access_token = vk_integration.access_token
        
        # 1. Получить upload_url
        params = {
            'peer_id': chat_id,
            'access_token': access_token,
            'v': '5.199',
        }
        resp = requests.get('https://api.vk.com/method/photos.getMessagesUploadServer', params=params)
        try:
            upload_url = resp.json().get('response', {}).get('upload_url')
        except Exception as e:
            return JsonResponse({'error': 'VK upload_url error', 'vk': resp.text, 'exception': str(e)}, status=502)
        if not upload_url:
            return JsonResponse({'error': 'VK upload_url error', 'vk': resp.text}, status=502)
        # 2. Загрузить файл на upload_url
        upload_resp = requests.post(upload_url, files={'photo': file})
        try:
            upload_data = upload_resp.json()
        except Exception as e:
            return JsonResponse({'error': 'VK upload_resp error', 'vk': upload_resp.text, 'exception': str(e)}, status=502)
        # 3. Сохранить фото через photos.saveMessagesPhoto
        save_params = {
            'access_token': access_token,
            'v': '5.199',
            'photo': upload_data.get('photo'),
            'server': upload_data.get('server'),
            'hash': upload_data.get('hash'),
        }
        save_resp = requests.post('https://api.vk.com/method/photos.saveMessagesPhoto', data=save_params)
        try:
            save_data = save_resp.json()
        except Exception as e:
            return JsonResponse({'error': 'VK save_resp error', 'vk': save_resp.text, 'exception': str(e)}, status=502)
        if 'response' not in save_data or not save_data['response']:
            return JsonResponse({'error': 'VK save photo error', 'vk': save_data}, status=502)
        photo_obj = save_data['response'][0]
        attachment_id = f"photo{photo_obj['owner_id']}_{photo_obj['id']}"

        # --- Сохраняем файл в Minio через Django storage ---
        filename = f"vk_uploads/{uuid.uuid4().hex}{ext}"
        # Сохраняем файл (file может быть InMemoryUploadedFile, поэтому читаем его заново)
        file.seek(0)
        saved_path = default_storage.save(filename, ContentFile(file.read()))
        media_url = default_storage.url(saved_path)

        return JsonResponse({'attachment_id': attachment_id, 'media_url': media_url})
    except Exception as e:
        import traceback
        return JsonResponse({'error': str(e), 'trace': traceback.format_exc()}, status=500)

@csrf_exempt
def vk_upload_audio(request):
    """Загрузка аудиосообщения в VK и возврат attachment_id"""
    if request.method != 'POST':
        return JsonResponse({'error': 'Only POST allowed'}, status=405)
    try:
        file = request.FILES['file']
        chat_id = request.POST.get('chat_id')
        group_id = request.POST.get('group_id')
        user_id = request.POST.get('user_id')
        if not file or not chat_id or not group_id or not user_id:
            return JsonResponse({'error': 'file, chat_id, group_id, user_id required'}, status=400)
        
        # Получаем VKIntegration для группы
        vk_integration = VKIntegration.objects.filter(group_id=group_id).first()
        if not vk_integration:
            return JsonResponse({'error': 'No VKIntegration for this group'}, status=400)
        access_token = vk_integration.access_token
        
        # 1. Получить upload_url для аудиосообщения
        params = {
            'peer_id': chat_id,
            'access_token': access_token,
            'v': '5.199',
            'type': 'audio_message',
        }
        resp = requests.get('https://api.vk.com/method/docs.getMessagesUploadServer', params=params)
        upload_url = resp.json().get('response', {}).get('upload_url')
        if not upload_url:
            return JsonResponse({'error': 'VK upload_url error', 'vk': resp.json()}, status=502)
        # 2. Загрузить файл на upload_url
        upload_resp = requests.post(upload_url, files={'file': file})
        upload_data = upload_resp.json()
        # 3. Сохранить аудиосообщение через docs.save
        save_params = {
            'access_token': access_token,
            'v': '5.199',
            'file': upload_data['file'],
        }
        save_resp = requests.post('https://api.vk.com/method/docs.save', data=save_params)
        save_data = save_resp.json()
        if 'response' not in save_data or not save_data['response']:
            return JsonResponse({'error': 'VK save audio error', 'vk': save_data}, status=502)
        doc_obj = save_data['response'][0]
        attachment_id = f"doc{doc_obj['owner_id']}_{doc_obj['id']}"
        return JsonResponse({'attachment_id': attachment_id})
    except Exception as e:
        import traceback
        return JsonResponse({'error': str(e), 'trace': traceback.format_exc()}, status=500)

@csrf_exempt
def vk_standalone_receive(request):
    if request.method != 'POST':
        return JsonResponse({'error': 'Only POST allowed'}, status=405)
    try:
        data = json.loads(request.body)
        user_id = str(data.get('user_id'))
        group_id = str(data.get('group_id'))
        text = data.get('text', '')
        vk_message_id = str(data.get('vk_message_id', ''))
        sender_id = str(data.get('sender_id', user_id))
        date = data.get('date')
        attachments = data.get('attachments', [])
        sender_name = None
        sender_screen_name = None
        # Получаем имя и ник через VK API, если sender_id != group_id
        if sender_id and group_id and sender_id != group_id:
            vk_integration = VKIntegration.objects.filter(group_id=group_id).first()
            if vk_integration:
                access_token = vk_integration.access_token
                try:
                    resp = requests.get('https://api.vk.com/method/users.get', params={
                        'user_ids': sender_id,
                        'access_token': access_token,
                        'v': '5.199',
                        'fields': 'screen_name'
                    })
                    resp_json = resp.json()
                    if 'response' in resp_json and resp_json['response']:
                        user = resp_json['response'][0]
                        sender_name = f"{user.get('first_name','')} {user.get('last_name','')}".strip()
                        sender_screen_name = user.get('screen_name')
                except Exception as e:
                    print('VK users.get error:', e)
        from .models import VKChat, VKMessage
        chat, _ = VKChat.objects.get_or_create(chat_id=user_id, group_id=group_id)
        chat.updated_at = timezone.now()
        chat.save(update_fields=["updated_at"])
        msg, _ = VKMessage.objects.get_or_create(
            chat=chat,
            sender_id=sender_id,
            vk_message_id=vk_message_id,
            is_outgoing=False,
            defaults={
                "text": text,
                "created_at": timezone.datetime.fromtimestamp(date, tz=timezone.utc) if date else timezone.now(),
                "is_read": False,
                "sender_name": sender_name or '',
                "sender_screen_name": sender_screen_name or ''
            }
        )
        # Если сообщение уже было, но имя не заполнено — обновить
        if (not msg.sender_name or not msg.sender_screen_name) and (sender_name or sender_screen_name):
            msg.sender_name = sender_name or ''
            msg.sender_screen_name = sender_screen_name or ''
            msg.save(update_fields=["sender_name", "sender_screen_name"])
        if not hasattr(msg, 'is_read') or msg.is_read is None:
            msg.is_read = False
            msg.save(update_fields=["is_read"])
        # attachments обработка опционально
        # --- ОТПРАВКА WebSocket new_message ---
        from django.contrib.auth import get_user_model
        from channels.layers import get_channel_layer
        from asgiref.sync import async_to_sync
        User = get_user_model()
        channel_layer = get_channel_layer()
        users = set(User.objects.filter(role='admin').values_list('id', flat=True))
        if chat.assigned_manager_id:
            users.add(chat.assigned_manager_id)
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
                    "event": "new_message",
                    "message": {
                        "chat_id": chat.chat_id,
                        "group_id": chat.group_id,
                        "text_content": msg.text,
                        "platform": "vk",
                        "created_at": msg.created_at.isoformat(),
                        "message_id": msg.vk_message_id,
                        "from_me": msg.is_outgoing,
                        "chat_name": chat.title or sender_name or sender_screen_name or f"VK Chat {chat.chat_id}",
                        "is_read": is_read,
                        "sender": {
                            "name": sender_name,
                            "screen_name": sender_screen_name,
                            "firstname": sender_name.split()[0] if sender_name else None,
                            "lastname": ' '.join(sender_name.split()[1:]) if sender_name and len(sender_name.split()) > 1 else None
                        },
                        "is_edit": False,
                        "is_deleted": False,
                        "replied_message": None,
                        "attachments": atts,
                    },
                },
            )
        return JsonResponse({'ok': True})
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)

@csrf_exempt
def read_vk_messages(request, chat_id, group_id):
    try:
        chat = VKChat.objects.get(chat_id=chat_id, group_id=group_id)
        unread_messages = VKMessage.objects.filter(chat=chat, is_read=False)
        unread_messages.update(is_read=True)
        return JsonResponse({"status": "ok", "updated_count": unread_messages.count()})
    except VKChat.DoesNotExist:
        return JsonResponse({"error": "Чат не найден"}, status=404)

@csrf_exempt
@require_POST
def clear_vk_chat(request, chat_id, group_id):
    try:
        from .models import VKChat, VKMessage
        chat = VKChat.objects.get(chat_id=chat_id, group_id=group_id)
        deleted_count, _ = VKMessage.objects.filter(chat=chat).delete()
        return JsonResponse({"status": "ok", "deleted_count": deleted_count})
    except VKChat.DoesNotExist:
        return JsonResponse({"error": "Чат не найден"}, status=404)
    except Exception as e:
        return JsonResponse({"error": str(e)}, status=500)

# Новые API для управления VK интеграциями
class VKIntegrationAPIView(APIView):
    permission_classes = [IsAuthenticated]
    
    def get(self, request):
        """Получить список VK интеграций"""
        try:
            integrations = VKIntegration.objects.filter(user=request.user)
            data = []
            for integration in integrations:
                data.append({
                    'id': integration.id,
                    'group_id': integration.group_id,
                    'access_token': integration.access_token[:20] + "..." + integration.access_token[-10:] if integration.access_token else None,
                    'confirmation_code': integration.confirmation_code,
                    'created_at': integration.created_at.isoformat(),
                    'updated_at': integration.updated_at.isoformat(),
                    'token_expires': integration.token_expires.isoformat() if integration.token_expires else None,
                })
            return Response(data)
        except Exception as e:
            return Response({'error': str(e)}, status=500)
    
    def post(self, request):
        """Создать новую VK интеграцию"""
        try:
            group_id = request.data.get('group_id')
            access_token = request.data.get('access_token')
            
            if not group_id or not access_token:
                return Response({'error': 'group_id и access_token обязательны'}, status=400)
            
            # Проверяем токен через VK API
            import requests
            params = {
                'access_token': access_token,
                'v': '5.199'
            }
            response = requests.get('https://api.vk.com/method/groups.getById', params=params)
            data = response.json()
            
            if 'error' in data:
                return Response({'error': f'Неверный токен: {data["error"].get("error_msg", "Неизвестная ошибка")}'}, status=400)
            
            # Создаем интеграцию
            integration = VKIntegration.objects.create(
                user=request.user,
                group_id=group_id,
                access_token=access_token
            )
            
            return Response({
                'id': integration.id,
                'group_id': integration.group_id,
                'confirmation_code': integration.confirmation_code,
                'message': 'VK интеграция успешно создана'
            })
            
        except Exception as e:
            return Response({'error': str(e)}, status=500)

class VKIntegrationDetailAPIView(APIView):
    permission_classes = [IsAuthenticated]
    
    def get(self, request, integration_id):
        """Получить детали VK интеграции"""
        try:
            integration = VKIntegration.objects.get(id=integration_id, user=request.user)
            return Response({
                'id': integration.id,
                'group_id': integration.group_id,
                'access_token': integration.access_token,
                'refresh_token': integration.refresh_token,
                'device_id': integration.device_id,
                'confirmation_code': integration.confirmation_code,
                'token_expires': integration.token_expires.isoformat() if integration.token_expires else None,
                'created_at': integration.created_at.isoformat(),
                'updated_at': integration.updated_at.isoformat(),
            })
        except VKIntegration.DoesNotExist:
            return Response({'error': 'Интеграция не найдена'}, status=404)
        except Exception as e:
            return Response({'error': str(e)}, status=500)
    
    def put(self, request, integration_id):
        """Обновить VK интеграцию"""
        try:
            integration = VKIntegration.objects.get(id=integration_id, user=request.user)
            
            # Обновляем поля
            if 'group_id' in request.data:
                integration.group_id = request.data['group_id']
            if 'access_token' in request.data:
                integration.access_token = request.data['access_token']
            if 'refresh_token' in request.data:
                integration.refresh_token = request.data['refresh_token']
            if 'device_id' in request.data:
                integration.device_id = request.data['device_id']
            if 'token_expires' in request.data:
                integration.token_expires = request.data['token_expires']
            
            integration.save()
            
            return Response({
                'message': 'VK интеграция успешно обновлена',
                'id': integration.id
            })
            
        except VKIntegration.DoesNotExist:
            return Response({'error': 'Интеграция не найдена'}, status=404)
        except Exception as e:
            return Response({'error': str(e)}, status=500)
    
    def delete(self, request, integration_id):
        """Удалить VK интеграцию"""
        try:
            integration = VKIntegration.objects.get(id=integration_id, user=request.user)
            integration.delete()
            return Response({'message': 'VK интеграция удалена'})
        except VKIntegration.DoesNotExist:
            return Response({'error': 'Интеграция не найдена'}, status=404)
        except Exception as e:
            return Response({'error': str(e)}, status=500)

class VKIntegrationTestAPIView(APIView):
    permission_classes = [IsAuthenticated]
    
    def post(self, request, integration_id):
        """Протестировать VK интеграцию"""
        try:
            integration = VKIntegration.objects.get(id=integration_id, user=request.user)
            
            import requests
            params = {
                'access_token': integration.access_token,
                'v': '5.199'
            }
            response = requests.get('https://api.vk.com/method/groups.getById', params=params)
            data = response.json()
            
            if 'error' in data:
                return Response({
                    'success': False,
                    'error': data['error'].get('error_msg', 'Неизвестная ошибка'),
                    'error_code': data['error'].get('error_code')
                })
            else:
                group_info = data.get('response', [{}])[0]
                return Response({
                    'success': True,
                    'group_name': group_info.get('name'),
                    'group_screen_name': group_info.get('screen_name'),
                    'group_type': group_info.get('type'),
                    'group_photo': group_info.get('photo_200')
                })
                
        except VKIntegration.DoesNotExist:
            return Response({'error': 'Интеграция не найдена'}, status=404)
        except Exception as e:
            return Response({'error': str(e)}, status=500)

class VKIntegrationStartBotAPIView(APIView):
    permission_classes = [IsAuthenticated]
    
    def post(self, request, integration_id):
        """Запустить VK LongPoll бота для интеграции"""
        try:
            integration = VKIntegration.objects.get(id=integration_id, user=request.user)
            
            # Путь к файлу бота
            bot_file = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), 'vk_longpoll_standalone.js')
            
            if not os.path.exists(bot_file):
                return Response({'error': f'Файл бота не найден: {bot_file}'}, status=404)
            
            # Запускаем бота в фоновом режиме
            env = os.environ.copy()
            env['GROUP_ID'] = str(integration.group_id)
            env['ACCESS_TOKEN'] = integration.access_token
            env['CRM_URL'] = f"{request.scheme}://{request.get_host()}/messaging/api/vk/standalone/"
            
            process = subprocess.Popen(
                ['node', bot_file],
                env=env,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE
            )
            
            return Response({
                'success': True,
                'message': f'VK LongPoll бот для группы {integration.group_id} запущен',
                'pid': process.pid
            })
            
        except VKIntegration.DoesNotExist:
            return Response({'error': 'Интеграция не найдена'}, status=404)
        except Exception as e:
            return Response({'error': str(e)}, status=500)

# --- Получение имени VK по sender_id, если не найдено ---
def get_vk_user_name(sender_id, access_token):
    import requests
    try:
        resp = requests.get('https://api.vk.com/method/users.get', params={
            'user_ids': sender_id,
            'access_token': access_token,
            'v': '5.199',
            'fields': 'screen_name'
        })
        resp_json = resp.json()
        if 'response' in resp_json and resp_json['response']:
            user = resp_json['response'][0]
            sender_name = f"{user.get('first_name','')} {user.get('last_name','')}".strip()
            sender_screen_name = user.get('screen_name')
            return sender_name, sender_screen_name
    except Exception as e:
        print('get_vk_user_name error:', e)
    return '', ''

class ChatListAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user
        offset = int(request.query_params.get('offset', 0))
        limit = int(request.query_params.get('limit', 100))
        account = request.query_params.get('account')
        search = request.query_params.get('search')

        from management.models import AccountAccess
        from .models import VKChat, VKMessage
        from django.utils import timezone
        # --- Фильтрация по роли пользователя ---
        if user.role == 'admin' or user.is_superuser:
            qs = Chat.objects.all()
        else:
            access = AccountAccess.objects.filter(user=user)
            access_q = Q()
            for a in access:
                if a.account_platform and a.account_user_id:
                    access_q |= Q(user_id=a.account_user_id, platform=a.account_platform)
            qs = Chat.objects.filter(access_q)

        # --- Аннотация датой последнего сообщения ---
        latest_message_subquery = Message.objects.filter(
            chat=OuterRef('pk')
        ).order_by('-created_at')
        qs = qs.annotate(
            last_message=Subquery(
                latest_message_subquery.values('text_content')[:1],
                output_field=TextField()
            ),
            last_message_date=Subquery(
                latest_message_subquery.values('created_at')[:1],
                output_field=DateTimeField()
            ),
            is_last_message_read=Subquery(
                latest_message_subquery.values('is_read')[:1],
                output_field=BooleanField()
            ),
            is_last_message_from_me=Subquery(
                latest_message_subquery.values('from_me')[:1],
                output_field=BooleanField()
            )
        )

        # --- Фильтрация по аккаунту и поиску ---
        if account and account != 'Все аккаунты':
            if account == 'ВКонтакте':
                pass  # VK чаты отдельно ниже
            else:
                if 'whatsapp' in account.lower():
                    qs = qs.filter(platform='whatsapp')
                elif 'avito' in account.lower():
                    qs = qs.filter(platform='avito')
        if search:
            qs = qs.filter(name__icontains=search)

        # --- Сортировка: сначала с датой, потом без ---
        qs = sorted(qs, key=lambda c: (c.last_message_date is not None, c.last_message_date or timezone.datetime.min), reverse=True)
        total = len(qs)
        chats = qs[offset:offset+limit]

        # --- VK чаты ---
        vk_chats = []
        if account in [None, '', 'Все аккаунты', 'ВКонтакте']:
            if user.role == 'admin' or user.is_superuser:
                vk_qs = VKChat.objects.all()
            else:
                vk_qs = VKChat.objects.filter(assigned_manager=user)
            for vk_chat in vk_qs:
                last_message_obj = VKMessage.objects.filter(chat=vk_chat).order_by('-created_at').first()
                last_message = last_message_obj.text if last_message_obj else None
                last_message_date = last_message_obj.created_at if last_message_obj else None
                is_last_message_read = not last_message_obj or last_message_obj.is_read
                is_last_message_from_me = last_message_obj.is_outgoing if last_message_obj else False
                chat_name = last_message_obj.sender_name if last_message_obj and last_message_obj.sender_name else (vk_chat.title or f"VK Chat {vk_chat.chat_id}")
                vk_chats.append({
                    'id': f'vk_{vk_chat.id}',
                    'chat_id': vk_chat.chat_id,
                    'user_id': None,
                    'platform': 'vk',
                    'name': chat_name,
                    'last_message': last_message,
                    'last_message_date': last_message_date.isoformat() if last_message_date else None,
                    'is_last_message_read': is_last_message_read,
                    'is_last_message_from_me': is_last_message_from_me,
                    'user_url': None,
                    'ad_text': None,
                    'ad_price': None,
                    'ad_url': None,
                    'photo_url': None,
                    'account_name': 'ВКонтакте',
                    'group_id': vk_chat.group_id,
                    'is_no_reply_needed': False,
                })
        # --- Сериализация ---
        serialized_data = []
        for chat in chats:
            chat_data = ChatSerializer(chat).data
            chat_data['last_message'] = getattr(chat, 'last_message', None)
            chat_data['last_message_date'] = chat.last_message_date.isoformat() if chat.last_message_date else None
            chat_data['is_last_message_read'] = getattr(chat, 'is_last_message_read', True)
            chat_data['is_last_message_from_me'] = getattr(chat, 'is_last_message_from_me', False)
            if chat.platform == 'whatsapp':
                acc = WhatsAppAccount.objects.filter(phone_number=chat.user_id).first()
                chat_data['account_name'] = acc.name if acc else 'Без имени'
            elif chat.platform == 'avito':
                acc = AvitoAccount.objects.filter(user_id=chat.user_id).first()
                chat_data['account_name'] = acc.name if acc else 'Без имени'
            else:
                chat_data['account_name'] = ''
            serialized_data.append(chat_data)
        # Добавляем VK чаты
        serialized_data += vk_chats
        # Итоговая сортировка (ещё раз, чтобы VK чаты тоже были по дате)
        serialized_data = sorted(serialized_data, key=lambda c: (c['last_message_date'] is not None, c['last_message_date'] or ''), reverse=True)
        return Response({
            'results': serialized_data,
            'total': len(serialized_data),
        })

class MarkChatVerifiedReadView(APIView):
    permission_classes = [IsAuthenticated]
    
    def post(self, request, chat_id, user_id=None, platform=None):
        user = request.user
        if user.role != "verifier":
            return Response({"error": "Доступ запрещён"}, status=403)
        if platform == "vk":
            chat = VKChat.objects.filter(chat_id=chat_id, group_id=user_id).first()
        else:
            chat = Chat.objects.filter(chat_id=chat_id, user_id=user_id, platform=platform).first()
            if not chat:
                chat = Chat.objects.filter(chat_id=chat_id, platform=platform).first()
            debug_matches = []
            if not chat:
                base_chat_id = chat_id
                if chat_id.startswith('u2u-') or chat_id.startswith('u2i-'):
                    base_chat_id = chat_id.split('-', 1)[1]
                for c in Chat.objects.filter(platform=platform):
                    debug_matches.append({"db_chat_id": c.chat_id, "base_chat_id": base_chat_id, "match": base_chat_id.lower() in c.chat_id.lower()})
                    if base_chat_id.lower() in c.chat_id.lower():
                        chat = c
                        break
                if not chat:
                    all_chats = list(Chat.objects.filter(platform=platform).values('chat_id','name'))
                    return Response({"error": "Чат не найден", "all_chats": all_chats, "base_chat_id": base_chat_id, "debug_matches": debug_matches, "requested": {"chat_id": chat_id, "user_id": user_id, "platform": platform}}, status=404)
        if not chat:
            return Response({"error": "Чат не найден"}, status=404)
        chat.is_verified_read = True
        chat.save(update_fields=["is_verified_read"])
        return Response({"result": "success"}, status=200)

@csrf_exempt
@require_POST
def mark_chat_no_reply(request, chat_id, user_id=None, platform=None):
    try:
        if platform == 'vk':
            from .models import VKChat
            chat = VKChat.objects.get(chat_id=chat_id, group_id=user_id)
            chat.is_no_reply_needed = True
            chat.save(update_fields=["is_no_reply_needed"])
        else:
            from .models import Chat
            chat = Chat.objects.get(chat_id=chat_id, user_id=user_id, platform=platform)
            chat.is_no_reply_needed = True
            chat.save(update_fields=["is_no_reply_needed"])
        return JsonResponse({"status": "ok"})
    except Exception as e:
        return JsonResponse({"error": str(e)}, status=400)

class AvitoAccountsView(APIView):
    permission_classes = [IsAuthenticated]
    def get(self, request, format=None):
        user = request.user
        if hasattr(user, 'role') and user.role == 'admin':
            accounts = AvitoAccount.objects.all()
        else:
            accounts = AvitoAccount.objects.filter(is_active=True)
        data = []
        for acc in accounts:
            data.append({
                "user_id": acc.user_id or '', 
                "name": acc.name or '', 
                "platform": "avito", 
                "id": acc.id,
                "is_active": acc.is_active,
                "created_at": acc.created_at,
                "updated_at": acc.updated_at
            })
        return Response(data)

class VKIntegrationsView(APIView):
    permission_classes = [IsAuthenticated]
    def get(self, request, format=None):
        from messaging.models import VKIntegration
        user = request.user
        if hasattr(user, 'role') and user.role == 'admin':
            integrations = VKIntegration.objects.all()
        else:
            integrations = VKIntegration.objects.filter(user=user)
        data = []
        for vk in integrations:
            data.append({
                "user_id": vk.group_id, 
                "name": f"ВКонтакте: {vk.group_id}", 
                "platform": "vk",
                "id": vk.id,
                "group_id": vk.group_id,
                "is_active": True,
                "created_at": vk.created_at,
                "updated_at": vk.updated_at
            })
        return Response(data)
