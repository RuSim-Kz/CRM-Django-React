from channels.generic.websocket import AsyncWebsocketConsumer
from channels.db import database_sync_to_async
import json
from .models import WhatsAppAccount
from django.db.models import F
from messaging.models import Chat, Message
from django.utils import timezone
from datetime import datetime
import base64
import os
from django.conf import settings
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
import mimetypes

class WhatsAppConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        print(f"WhatsApp WebSocket connecting: {self.channel_name}")
        try:
            # Получаем phone_number из URL
            self.phone_number = self.scope['url_route']['kwargs'].get('phone_number', '')
            if self.phone_number:
                self.room_group_name = f"whatsapp_{self.phone_number}"
                await self.channel_layer.group_add(self.room_group_name, self.channel_name)
            else:
                # Для общего соединения используем группу "whatsapp"
                self.room_group_name = "whatsapp"
                await self.channel_layer.group_add(self.room_group_name, self.channel_name)

            await self.accept()
            print(f"WhatsApp WebSocket accepted: {self.channel_name}")
            
            # Отправляем статус подключения, если есть номер телефона
            if self.phone_number:
                account_status = await self.get_account_status(self.phone_number)
                await self.send(text_data=json.dumps(account_status))
        except Exception as e:
            print(f"Ошибка при установке WhatsApp соединения: {e}")
            await self.close()

    async def disconnect(self, close_code):
        print(f"WhatsApp WebSocket disconnected: {self.channel_name} with code {close_code}")
        try:
            if hasattr(self, 'room_group_name'):
                await self.channel_layer.group_discard(self.room_group_name, self.channel_name)
        except Exception as e:
            print(f"Ошибка при отключении WhatsApp: {e}")

    async def receive(self, text_data):
        try:
            data = json.loads(text_data)
            action = data.get('action')
            if action == 'qr_code_generated':
                await self.update_qr_code(data.get('phone_number'), data.get('qr_code'))
            elif action == 'status_update':
                await self.update_account_status(data.get('phone_number'), data.get('is_connected'))
            elif action == 'message':
                await self.save_whatsapp_message(data)
            elif action == 'chats_list':
                await self.sync_chats_list(data)
            else:
                await self.whatsapp_message(data)
        except Exception as e:
            print(f"Ошибка при получении WhatsApp сообщения: {e}")

    async def whatsapp_message(self, event):
        try:
            await self.send(text_data=json.dumps(event))
        except Exception as e:
            print(f"Ошибка при отправке WhatsApp сообщения: {e}")

    @database_sync_to_async
    def get_account_status(self, phone_number):
        try:
            account = WhatsAppAccount.objects.filter(phone_number=phone_number).first()
            if account:
                return {
                    'action': 'status',
                    'phone_number': account.phone_number,
                    'is_connected': account.is_connected,
                    'qr_code': account.qr_code,
                }
            return {
                'action': 'status',
                'phone_number': phone_number,
                'is_connected': False,
                'qr_code': None
            }
        except Exception as e:
            print(f"Ошибка при получении статуса аккаунта: {e}")
            return {
                'action': 'error',
                'message': str(e)
            }

    @database_sync_to_async
    def update_qr_code(self, phone_number, qr_code):
        try:
            # Сначала проверяем, существует ли уже аккаунт
            account = WhatsAppAccount.objects.filter(phone_number=phone_number).first()
            
            if account:
                # Если аккаунт уже существует, просто обновляем QR-код
                account.qr_code = qr_code
                account.is_connected = False
                account.save()
            else:
                # Если аккаунта нет, создаем новый
                WhatsAppAccount.objects.create(
                    phone_number=phone_number,
                    name=f"WhatsApp {phone_number}",
                    qr_code=qr_code,
                    is_connected=False
                )
            
            return {'status': 'success'}
        except Exception as e:
            print(f"Ошибка при обновлении QR-кода: {e}")
            return {'status': 'error', 'message': str(e)}

    @database_sync_to_async
    def update_account_status(self, phone_number, is_connected):
        try:
            WhatsAppAccount.objects.filter(phone_number=phone_number).update(
                is_connected=is_connected
            )
            return {'status': 'success'}
        except Exception as e:
            print(f"Ошибка при обновлении статуса аккаунта: {e}")
            return {'status': 'error', 'message': str(e)}
            
    @database_sync_to_async
    def sync_chats_list(self, data):
        """
        Синхронизирует список чатов WhatsApp с базой данных.
        """
        try:
            client_id = data.get('clientId')  # Номер телефона аккаунта WhatsApp
            chats = data.get('chats', [])
            
            print(f"Синхронизация {len(chats)} чатов для аккаунта {client_id}")
            
            # Обновляем или создаем каждый чат
            for chat_data in chats:
                chat_id = chat_data.get('chat_id')
                name = chat_data.get('name')
                
                if chat_id and name:
                    chat, created = Chat.objects.update_or_create(
                        chat_id=chat_id,
                        user_id=client_id,
                        platform='whatsapp',
                        defaults={
                            'name': name,
                        }
                    )
                    
                    # Если чат уже существовал и имя изменилось, обновляем его
                    if not created and chat.name != name:
                        chat.name = name
                        chat.save()
            
            return {'status': 'success', 'count': len(chats)}
        except Exception as e:
            print(f"Ошибка при синхронизации чатов WhatsApp: {e}")
            return {'status': 'error', 'message': str(e)}

    @database_sync_to_async
    def save_whatsapp_message(self, data):
        """
        Сохраняет сообщение WhatsApp в базе данных.
        """
        try:
            # Получаем информацию из данных сообщения
            print("Получено сообщение", data)
            chat_id = data.get('chat_id')
            client_id = data.get('clientId')  # Номер телефона аккаунта WhatsApp
            message_id = data.get('message_id')
            message_type = data.get('message_type', 'text')
            text_content = data.get('text_content', '')
            from_me = data.get('from_me', False)
            timestamp = data.get('timestamp')
            is_deleted = data.get("is_deleted")
            media_url = data.get('media_url')
            replied_message_id = data.get('replied_message_id')
            sender_id = data.get('sender_id')
            is_edit = data.get("is_changed", False)
            from django.contrib.auth import get_user_model
            User = get_user_model()
            sender = User.objects.filter(id=sender_id).first()

            # Конвертируем timestamp в datetime
            if timestamp:
                created_at = datetime.fromtimestamp(timestamp)
            else:
                created_at = timezone.now()
            
            chat_name = data.get('sender_name', f"WhatsApp Чат {chat_id}")
            
            if not chat_name:
                chat_name = chat_id

            defaults = {
                'name': chat_name
            }

            if data.get('sender_url'):
                defaults['photo_url'] = data['sender_url']

            chat, created = Chat.objects.update_or_create(
                chat_id=chat_id,
                user_id=client_id,
                platform='whatsapp',
                defaults=defaults
            )
            if is_deleted:
                message, created = Message.objects.update_or_create(
                    message_id=message_id,
                    chat=chat,
                    defaults={
                        'is_deleted' : is_deleted,
                        'is_edit' : is_edit
                    }
                )
                return {'status': 'success', 'message_id': message_id}
            # Определяем тип сообщения для Django модели
            django_message_type = 'text'
            if message_type in ['image', 'video', 'audio', 'file']:
                django_message_type = message_type
            elif message_type == "ptt":
                django_message_type = "audio"
            elif message_type == "chat":
                django_message_type = "text"
            elif message_type == "sticker":
                django_message_type = "image"
            elif message_type == "location":
                django_message_type = "image"
                media_url = "data:image/jpeg;base64,"+text_content
                text_content = "ГЕОЛОКАЦИЯ"
            elif message_type == "document":
                django_message_type = "file"
            elif message_type == "poll_creation":
                text_content = "!!![Системное сообщение] Пользователь отправил опрос!!!"
                django_message_type = "text"
            elif message_type == "event_creation":
                text_content = "!!![Системное сообщение] Пользователь создал мероприятие!!!"
                django_message_type = "text"
            # Обработка медиафайла если есть
            file_path = None
            if media_url and media_url.startswith('data:'):
                print(data)
                try:
                    # Парсим base64 данные
                    header, encoded = media_url.split(',', 1)
                    media_type = header.split(':')[1].split(';')[0]
                    
                    # Определяем расширение файла
                    MIME_EXTENSIONS = {
                        'image/jpeg': '.jpg',
                        'image/webp': '.webp',
                        'image/png': '.png',
                        'audio/ogg': '.ogg',
                        'audio/mpeg': '.mp3',
                        'video/mp4': '.mp4',
                        'application/pdf': '.pdf',
                        'application/msword': '.doc',
                        'application/vnd.openxmlformats-officedocument.wordprocessingml.document': '.docx',
                        'application/vnd.ms-excel': '.xls',
                        'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet': '.xlsx',
                        'application/vnd.ms-powerpoint': '.ppt',
                        'application/vnd.openxmlformats-officedocument.presentationml.presentation': '.pptx',
                        'comma-separated-values' : '.csv'
                    }

                    ext = MIME_EXTENSIONS.get(media_type)
                    if not ext:
                        ext = mimetypes.guess_extension(media_type)
                        if ext is None:
                            ext = '.' + media_type.split('/')[-1]
                    
                    directory = f"private/whatsapp/{client_id}/{chat_id}"
                    filename = data.get("filename", f"{message_id}{ext}")
                    file_path = f"{directory}/{filename}"

                    file_content = ContentFile(base64.b64decode(encoded))
                    file_path = default_storage.save(file_path, file_content)
                    
                except Exception as e:
                    print(f"Ошибка при сохранении медиафайла: {e}")
            # Сохраняем сообщение

            if replied_message_id:
                replied_message = Message.objects.filter(chat=chat, message_id=replied_message_id).first()
            else:
                replied_message = None

            defaults = {
                'from_me': from_me,
                'created_at': created_at,
                'message_type': django_message_type,
                'text_content': text_content,
                'media_url': file_path if file_path else media_url,
                'is_read': True if from_me else False,
                'is_edit': is_edit,
                'is_deleted': is_deleted,
                'replied_message': replied_message if replied_message else None,
            }

            if sender is not None:
                defaults['sender'] = sender

            message, created = Message.objects.update_or_create(
                message_id=message_id,
                chat=chat,
                defaults=defaults
            )
            
            return {'status': 'success', 'message_id': message_id}
        except Exception as e:
            print(f"Ошибка при сохранении сообщения WhatsApp: {e}")
            return {'status': 'error', 'message': str(e)}
        
    async def send_whatsapp_message(self, event):
        """Обработчик для исходящих сообщений"""
        try:
            message_data = event['message']
            
            # Добавляем дополнительные данные для клиента WhatsApp
            message_data['type'] = 'whatsapp_message'
            await self.send(text_data=json.dumps(message_data))
        except Exception as e:
            print(f"Error sending WhatsApp message: {str(e)}")

    async def edit_whatsapp_message(self, event):
        """Обработчик для изменения сообщений"""
        try:
            message_data = event['message']
            message_data["action"] = "edit_message"
            await self.send(text_data=json.dumps(message_data))
        except Exception as e:
            print(f"Error sending WhatsApp message: {str(e)}")