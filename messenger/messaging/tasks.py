from celery import shared_task
from accounts.models import AvitoAccount
from .models import Chat, Message, VKAttachment, VKMessage, VKChat, PinChat, VKIntegration
import requests
import re
from django.utils.timezone import datetime
from django.core.files.storage import default_storage
from django.core.files.base import ContentFile
import mimetypes
from django.utils.timezone import make_aware
import time
from channels.layers import get_channel_layer
from asgiref.sync import async_to_sync
from django.contrib.auth import get_user_model
import logging
from django.db import models
from requests.exceptions import Timeout

def create_message_object(message, chat, account):
    try:
        print("Пытаемся создать сообщение")
        headers = {
            'Authorization': f'Bearer {account.access_token}',
            'Content-Type': 'application/json',
        }

        message_id = message['id']
        author_id = message['author_id']
        created_timestamp = message['created']
        content = message.get('content', {})
        message_type = message['type']
        created_at = make_aware(datetime.fromtimestamp(created_timestamp))
        from_me = (str(author_id).strip() == str(chat.user_id).strip())
        if message_type in ['text', 'link', 'location', 'system']:
            message_type = 'text'
            text_content = content.get('text', '')
            media_url = None
        elif message_type == 'call':
            message_type = 'text'
            text_content = None
            media_url = None
        else: #Остальные типы сообщений: image, voice
            text_content = None      
            if message_type == 'image':
                sizes = content.get('image', {}).get('sizes', {})
                if sizes:
                    largest_size = sorted(sizes.keys(), key=lambda x: int(x.split('x')[0]), reverse=True)[0]
                    media_url = sizes[largest_size].rstrip('?')
                    try:
                        image_response = requests.get(media_url, timeout=10)
                        if image_response.status_code == 200:
                            # Определяем расширение файла
                            content_type = image_response.headers.get('Content-Type', 'image/jpeg')  # дефолтное значение
                            extension = mimetypes.guess_extension(content_type) or 'bin'
                            file_path = f"private/avito/{chat.user_id}/{chat.chat_id}/{message_id}{extension}"
                            default_storage.save(file_path, ContentFile(image_response.content))
                            media_url = file_path
                        else:
                            media_url = None
                    except Timeout:
                        print(f"Timeout при скачивании изображения {media_url}")
                        media_url = None
                    except Exception as e:
                        print(f"Ошибка при скачивании изображения {media_url}: {e}")
                        media_url = None
            elif message_type == 'video':
                media_url = None
                text_content = '!!!Пользователь отправил видео, но пока что авито не дает возможность просматривать его!!!'
            elif message_type == 'voice':
                message_type = 'audio'
                voice_id = content.get('voice', {}).get('voice_id')
                if voice_id:
                    url = f"https://api.avito.ru/messenger/v1/accounts/{chat.user_id}/getVoiceFiles?voice_ids={voice_id}"
                    try:
                        response = requests.get(url, headers=headers, timeout=10)
                        if response.status_code == 200:
                            data = response.json()
                            voices_urls = data.get("voices_urls", {})
                            voice_url = voices_urls.get(voice_id)
                            if voice_url:
                                try:
                                    voice_response = requests.get(voice_url, timeout=10)
                                    if voice_response.status_code == 200:
                                        content_type = voice_response.headers.get('Content-Type', 'audio/mp4')
                                        extension = mimetypes.guess_extension(content_type) or '.mp4'
                                        if 'opus' in content_type or 'mp4' in content_type:
                                            extension = '.mp4'
                                        file_path = f"private/avito/{chat.user_id}/{chat.chat_id}/{message_id}{extension}"
                                        default_storage.save(file_path, ContentFile(voice_response.content))
                                        media_url = file_path
                                    else:
                                        print(f"Ошибка загрузки голосового сообщения: {voice_response.status_code}")
                                        media_url = None
                                except Timeout:
                                    print(f"Timeout при скачивании голосового сообщения {voice_url}")
                                    media_url = None
                                except Exception as e:
                                    print(f"Ошибка при скачивании голосового сообщения {voice_url}: {e}")
                                    media_url = None
                            else:
                                media_url = None
                        else:
                            print(f"Ошибка при получении ссылки на голосовое сообщение: {response.status_code}")
                            media_url = None
                    except Timeout:
                        print(f"Timeout при запросе к {url}")
                        media_url = None
                    except Exception as e:
                        print(f"Ошибка при запросе к {url}: {e}")
                        media_url = None
                else:
                    media_url = None
        
        Message.objects.update_or_create(
            message_id=message_id,
            defaults={
                'chat': chat,
                'from_me': from_me,
                'created_at': created_at,
                'message_type': message_type,
                'text_content': text_content,
                'media_url': media_url,
                'is_read': True if from_me else False,
            }
        )
    
    except Exception as e:
        print("Ошибка при создании, получении сообщения ", e)
    return


@shared_task
def process_avito_webhook_data(response_data):
    platform = 'avito'
    payload = response_data.get("payload")
    if not payload:
        print("Ошибка: нет payload в данных вебхука")
        return
        
    request_type = payload.get("type")
    print(f"Тип запроса: {request_type}")
    
    if request_type == 'message':
        value = payload.get("value")
        chat_id = value.get('chat_id') 
        user_id = value.get('user_id') 
        try:
            avito_account = AvitoAccount.objects.filter(user_id=user_id).first()
        except:
            print("Не найден аккаунт авито с id ", user_id)
            return
        
        if chat_id:
            try:
                #Если чат уже существует, то просто добавляем сообщение в базу
                chat = Chat.objects.get(chat_id=chat_id, user_id=user_id, platform=platform)
                create_message_object(value, chat, avito_account)

            except Chat.DoesNotExist:
                #Если чата не существует, создаем чат, выгружаем сообщения
                try:
                    url = f'https://api.avito.ru/messenger/v2/accounts/{user_id}/chats/{chat_id}'
                    headers = {
                        'Authorization': f'Bearer {avito_account.access_token}',
                        'Content-Type': 'application/json',
                    }
                    try:
                        response = requests.get(url, headers=headers, timeout=10)
                    except Timeout:
                        print(f"Timeout при запросе к {url}")
                        return
                    except Exception as e:
                        print(f"Ошибка при запросе к {url}: {e}")
                        return
                    print(f"Ответ API при получении информации о чате: {response.status_code} - {response.text}")
                    
                    if response.status_code == 200: 
                        chat_data = response.json()
                        context = chat_data.get('context')
                        value = context.get('value')
                        price_string = value.get('price_string', "0").split('—')[0]
                        ad_text = value.get('title')
                        ad_url = value.get('url')
                        ad_price = float((re.sub(r'[^\d,\.]', '', price_string)).replace(',','.'))
                        users = chat_data.get('users')
                        for user in users:
                            if user.get('id') != user_id:
                                name = user.get('name')
                                public_user_profile = user.get('public_user_profile', {})
                                user_url = public_user_profile.get('url')
                        # Перед созданием нового чата увеличиваем индекс у всех существующих
                        Chat.objects.all().update(index=models.F('index') + 1)
                        chat = Chat.objects.create(
                            chat_id=chat_id,
                            user_id=user_id,
                            platform=platform,
                            name=name,
                            user_url=user_url,
                            ad_text=ad_text,
                            ad_price=ad_price,
                            ad_url=ad_url
                        )
                        print(f"Чат с ID {chat_id} добавлен в базу данных.")
                        Chat.reindex_chats()

                        url = f"https://api.avito.ru/messenger/v3/accounts/{user_id}/chats/{chat_id}/messages?limit=50&offset=0"
                        print(1)
                        try:
                            response = requests.get(url, headers=headers, timeout=10)
                        except Timeout:
                            print(f"Timeout при запросе к {url}")
                            return
                        except Exception as e:
                            print(f"Ошибка при запросе к {url}: {e}")
                            return
                        print(2)
                        if response.status_code == 200:
                            messages_data = response.json()
                            messages = messages_data.get('messages')
                            print(len(messages))
                            for message in messages:
                                try:
                                    create_message_object(message, chat, avito_account)
                                except Exception as e:
                                    print("ошибка при выгрузке сообщения после создания чата ", e)
                        else:
                            print(f"Ошибка при получении сообщений из чата {chat_id}: {response.text}")
                    else:
                        print(f"Ошибка при запросе информации о чате {chat_id}: {response.text}")
                except Exception as e:
                    print("Что-то обвалилось на создании чата", e)

@shared_task
def fetch_vk_photo_url(vk_attachment_id, access_token, max_retries=5, delay=2):
    """Пытается получить прямую ссылку на фото VK по vk_attachment_id через VK API."""
    logger = logging.getLogger("fetch_vk_photo_url")
    owner_id, photo_id = vk_attachment_id.split('_')
    for _ in range(max_retries):
        get_photo_params = {
            'access_token': access_token,
            'v': '5.199',
            'photos': f'{owner_id}_{photo_id}'
        }
        photo_resp = requests.get('https://api.vk.com/method/photos.getById', params=get_photo_params)
        photo_data = photo_resp.json()
        logger.warning(f"VK API photos.getById: {photo_data}")
        if 'response' in photo_data and photo_data['response']:
            sizes = photo_data['response'][0].get('sizes', [])
            if sizes:
                url = max(sizes, key=lambda s: s.get('width', 0) * s.get('height', 0)).get('url', '')
                if url:
                    logger.warning(f"Обновляю VKAttachment {vk_attachment_id} url={url}")
                    VKAttachment.objects.filter(vk_attachment_id=vk_attachment_id).update(url=url)
                    return url
        time.sleep(delay)
    logger.error(f"Не удалось получить прямой url для VKAttachment {vk_attachment_id}, фото не будет отображаться!")
    return None

@shared_task
def send_vk_message_ws_async(vk_message_id):
    try:
        msg = VKMessage.objects.get(id=vk_message_id)
        chat = msg.chat
        User = get_user_model()
        channel_layer = get_channel_layer()
        users = set(User.objects.filter(role='admin').values_list('id', flat=True))
        if chat.assigned_manager_id:
            users.add(chat.assigned_manager_id)
        atts = []
        attachments = list(msg.attachments.all())
        has_photos = any(att.type == 'photo' for att in attachments)
        all_photos_have_url = all(
            att.type != 'photo' or (att.url and not att.url.startswith('https://vk.com/photo'))
            for att in attachments
        )
        for att in attachments:
            url = att.url
            if not url and att.vk_attachment_id:
                url = ''
            atts.append({
                'type': att.type,
                'media_url': url,
                'vk_attachment_id': att.vk_attachment_id,
                'extra': att.extra,
            })
        is_read = True if msg.is_outgoing else False
        if not has_photos or all_photos_have_url:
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
                            "chat_name": chat.title or f"VK Chat {chat.chat_id}",
                            "is_read": is_read,
                            "sender": None,
                            "is_edit": False,
                            "is_deleted": False,
                            "replied_message": None,
                            "attachments": atts,
                        },
                    },
                )
    except Exception as e:
        print('send_vk_message_ws_async error:', e)