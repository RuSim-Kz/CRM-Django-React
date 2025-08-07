import json
from channels.generic.websocket import AsyncWebsocketConsumer
from channels.middleware import BaseMiddleware
from channels.auth import AuthMiddlewareStack
from django.contrib.auth.models import AnonymousUser
from .models import Chat, Message, PinChat, VKChat, VKMessage
from accounts.models import WhatsAppAccount, AvitoAccount
from asgiref.sync import sync_to_async
from rest_framework_simplejwt.tokens import AccessToken
from django.contrib.auth import get_user_model
from channels.db import database_sync_to_async
from django.db.models import Q
from django.db.models import OuterRef, Subquery, TextField, DateTimeField, BooleanField, Max
from management.models import AccountAccess
from .models import PinVKChat
from urllib.parse import parse_qs
from datetime import datetime
from collections import defaultdict
import traceback

User = get_user_model()

@database_sync_to_async
def get_user(token_key):
    try:
        token = AccessToken(token_key)
        user_id = token.payload.get('user_id')
        return User.objects.get(id=user_id)
    except Exception as e:
        print(f"Ошибка аутентификации: {e}")
        return AnonymousUser()

class TokenAuthMiddleware(BaseMiddleware):
    def __init__(self, inner):
        self.inner = inner

    async def __call__(self, scope, receive, send):
        try:
            print(f"[WS MIDDLEWARE] scope={scope}")
            path = scope.get('path', '')
            if path.startswith('/ws/avito/') or path.startswith('/ws/whatsapp/'):
                print(f"[WS MIDDLEWARE] AnonymousUser for path={path}")
                scope['user'] = AnonymousUser()
                return await self.inner(scope, receive, send)
            query_string = scope.get('query_string', b'').decode()
            print(f"[WS MIDDLEWARE] query_string={query_string}")
            query_params = dict(q.split('=') for q in query_string.split('&') if q)
            token = query_params.get('token', None)
            print(f"[WS MIDDLEWARE] token={token}")
            if token:
                scope['user'] = await get_user(token)
                print(f"[WS MIDDLEWARE] user after token={scope['user']}")
            else:
                print(f"[WS MIDDLEWARE] No token, setting AnonymousUser")
                scope['user'] = AnonymousUser()
        except Exception as e:
            print(f"[WS MIDDLEWARE] Ошибка в middleware: {e}\n{traceback.format_exc()}")
            scope['user'] = AnonymousUser()
        return await self.inner(scope, receive, send)

class ChatConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        print(f"[WS CONNECT] channel_name={self.channel_name} path={self.scope.get('path', '')} user={self.scope.get('user', None)} scope={self.scope}")
        try:
            path = self.scope.get('path', '')
            if not path.startswith('/ws/chats/'):
                if isinstance(self.scope["user"], AnonymousUser):
                    print("[WS CONNECT] Unauthorized connection attempt, closing. user=AnonymousUser")
                    await self.close()
                    return
            self.chat_id = self.scope['url_route']['kwargs'].get('chat_id', None)
            print("[WS CONNECT] before group_add room")
            if self.chat_id:
                self.room_group_name = f"chat_{self.chat_id}"
                await self.channel_layer.group_add(self.room_group_name, self.channel_name)
            else:
                self.room_group_name = "whatsapp_general"
                await self.channel_layer.group_add(self.room_group_name, self.channel_name)
            print("[WS CONNECT] after group_add room")
            if not isinstance(self.scope["user"], AnonymousUser):
                self.user_group_name = f"user_{self.scope['user'].id}"
                print("[WS CONNECT] before group_add user")
                await self.channel_layer.group_add(self.user_group_name, self.channel_name)
                print("[WS CONNECT] after group_add user")
            print("[WS CONNECT] before accept")
            await self.accept()
            print(f"[WS CONNECT] WebSocket accepted: {self.channel_name}")
            await self.send(text_data=json.dumps({
                "event": "ready"
            }))
        except Exception as e:
            print(f"[WS CONNECT] Ошибка при установке соединения: {e}\n{traceback.format_exc()}")
            await self.close()

    async def disconnect(self, close_code):
        print(f"WebSocket disconnected: {self.channel_name} with code {close_code}")
        try:
            if hasattr(self, 'room_group_name'):
                await self.channel_layer.group_discard(self.room_group_name, self.channel_name)
        except Exception as e:
            print(f"Ошибка при отключении: {e}")
        try:
            if hasattr(self, 'user_group_name'):
                await self.channel_layer.group_discard(self.user_group_name, self.channel_name)
        except Exception as e:
            print(f"Ошибка при отключении персональной группы: {e}")

    async def receive(self, text_data):
        print(f"[WS RECEIVE] channel_name={self.channel_name} user={self.scope.get('user', None)} text_data={text_data}")
        try:
            data = json.loads(text_data)
            if data.get('type') == 'avito_webhook':
                await self.process_avito_webhook_data(data['payload'])
            elif data.get('type') == 'get_chats_batch_by_index':
                start_index = int(data.get('start_index', 1))
                end_index = int(data.get('end_index', 50))
                search = data.get('search', None)
                chats = await self.get_chats_batch_by_index(start_index, end_index, search)
                await self.send(text_data=json.dumps({
                    "event": "chats_batch_by_index",
                    "chats": chats,
                    "start_index": start_index,
                    "end_index": end_index
                }))
            elif data.get('type') == 'get_chats_batch':
                batch = int(data.get('batch', 0))
                batch_size = int(data.get('batch_size', 30))
                all_chats = await self.get_existing_chats()
                all_chats = sorted(all_chats, key=lambda c: c.get('last_message_date') or '', reverse=True)
                start = batch * batch_size
                end = start + batch_size
                batch_chats = all_chats[start:end]
                await self.send(text_data=json.dumps({
                    "event": "chats_batch",
                    "chats": batch_chats,
                    "batch": batch,
                    "total": len(all_chats),
                    "batch_size": batch_size
                }))
            elif data.get('type') == 'get_chat_messages':
                chat_id = data.get('chat_id')
                offset = int(data.get('offset', 0))
                limit = int(data.get('limit', 50))
                result = await self.get_chat_messages(chat_id, offset, limit)
                await self.send(text_data=json.dumps({
                    "event": "chat_messages",
                    "chat_id": chat_id,
                    "messages": result["messages"],
                    "offset": offset,
                    "limit": limit,
                    "totalCount": result["totalCount"]
                }))
            elif data.get('type') == 'get_chat_messages_count':
                chat_id = data.get('chat_id')
                count = await self.get_chat_messages_count(chat_id)
                await self.send(text_data=json.dumps({
                    "event": "chat_messages_count",
                    "chat_id": chat_id,
                    "count": count
                }))
            else:
                await self.chat_message(data)
        except Exception as e:
            print(f"[WS RECEIVE] Ошибка при получении сообщения: {e}\n{traceback.format_exc()}")
            try:
                await self.send(text_data=json.dumps({
                    "event": "error",
                    "error": str(e),
                    "trace": traceback.format_exc()
                }))
            except Exception as send_err:
                print(f"[WS RECEIVE] Ошибка при отправке ошибки по WS: {send_err}\n{traceback.format_exc()}")

    async def process_avito_webhook_data(self, response_data):
        try:
            # Отправляем данные в соответствующую группу чата
            await self.channel_layer.group_send(
                self.room_group_name,
                {
                    'type': 'chat_message',
                    'message': response_data,
                    'source': 'avito'
                }
            )
        except Exception as e:
            print(f"Ошибка при обработке данных от Авито: {e}")

    async def chat_message(self, event):
        try:
            await self.send(text_data=json.dumps(event))
        except Exception as e:
            print(f"Ошибка при отправке сообщения: {e}")

    @database_sync_to_async
    def get_existing_chats(self):
        try:
            user = self.scope['user']
            if isinstance(user, AnonymousUser):
                return []

            print(f"[get_existing_chats] user={user}, role={getattr(user, 'role', None)}")

            serialized = []
            if user.role == 'admin':
                chats = Chat.objects.all()
                vk_chats = VKChat.objects.all().order_by('-updated_at')
            else:
                access = list(AccountAccess.objects.filter(user=user).values_list('account_user_id', 'account_platform'))
                access_qs = Q()
                if access:
                    for user_id, platform in access:
                        access_qs |= Q(user_id=user_id, platform=platform)
                else:
                    access_qs = Q(pk__in=[])
                vk_chats = VKChat.objects.filter(assigned_manager=user).order_by('-updated_at')
                assigned_qs = Q(assigned_manager=user)
                chats = Chat.objects.filter(access_qs | assigned_qs).distinct()

            print(f"[get_existing_chats] Всего чатов до аннотаций: {chats.count()}")

            latest_message_subquery = Message.objects.filter(
                chat=OuterRef('pk')
            ).order_by('-created_at')
            chats = chats.annotate(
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
            ).values(
                'id',
                'chat_id',
                'user_id',
                'platform',
                'name',
                'last_message',
                'last_message_date',
                'is_last_message_read',
                'is_last_message_from_me',
                'user_url',
                'ad_text',
                'ad_price',
                'ad_url',
                'photo_url',
                'is_verified_read',
                'is_no_reply_needed',
            )

            for chat in chats:
                chat = dict(chat)
                chat['id'] = int(chat['id'])  # Гарантируем, что id всегда int
                if chat['last_message_date']:
                    chat['last_message_date'] = chat['last_message_date'].isoformat()
                else:
                    chat['last_message_date'] = ''
                if chat['platform'] == 'whatsapp':
                    acc = WhatsAppAccount.objects.filter(phone_number=chat['user_id']).first()
                    chat['account_name'] = acc.name if acc else 'Без имени'
                elif chat['platform'] == 'avito':
                    acc = AvitoAccount.objects.filter(user_id=chat['user_id']).first()
                    chat['account_name'] = acc.name if acc else 'Без имени'
                elif chat['platform'] == 'vk':
                    chat['account_name'] = 'ВКонтакте'
                else:
                    chat['account_name'] = ''
                serialized.append(chat)

            # VK чаты для admin и для менеджеров, где assigned_manager=user
            for vk_chat in vk_chats:
                last_message_obj = VKMessage.objects.filter(chat=vk_chat).order_by('-created_at').first()
                last_message = last_message_obj.text if last_message_obj else None
                last_message_date = last_message_obj.created_at.isoformat() if last_message_obj else ''
                is_last_message_read = not last_message_obj or last_message_obj.is_read
                is_last_message_from_me = last_message_obj.is_outgoing if last_message_obj else False
                chat_name = last_message_obj.sender_name if last_message_obj and last_message_obj.sender_name else (vk_chat.title or f"VK Chat {vk_chat.chat_id}")
                serialized.append({
                    'id': f'vk_{vk_chat.id}',
                    'chat_id': vk_chat.chat_id,
                    'user_id': None,
                    'platform': 'vk',
                    'name': chat_name,
                    'last_message': last_message,
                    'last_message_date': last_message_date,
                    'is_last_message_read': is_last_message_read,
                    'is_last_message_from_me': is_last_message_from_me,
                    'user_url': None,
                    'ad_text': None,
                    'ad_price': None,
                    'ad_url': None,
                    'photo_url': None,
                    'is_pinned': False,
                    'account_name': 'ВКонтакте',
                    'group_id': vk_chat.group_id,
                    'is_no_reply_needed': False,
                })

            print(f"[get_existing_chats] Всего чатов после сериализации: {len(serialized)}")
            with_date = [c for c in serialized if c['last_message_date']]
            without_date = [c for c in serialized if not c['last_message_date']]
            print(f"[get_existing_chats] Чатов с датой: {len(with_date)}, без даты: {len(without_date)}")

            chats_need_reply = [c for c in serialized if not c.get('is_no_reply_needed')]
            chats_no_reply = [c for c in serialized if c.get('is_no_reply_needed')]
            chats_need_reply = sorted(
                chats_need_reply, 
                key=lambda c: (c['last_message_date'] != '', c['last_message_date']), 
                reverse=True
            )
            chats_no_reply = sorted(
                chats_no_reply, 
                key=lambda c: (c['last_message_date'] != '', c['last_message_date']), 
                reverse=True
            )
            sorted_chats = chats_need_reply + chats_no_reply
            print(f"[get_existing_chats] Отдаём чатов: {len(sorted_chats)} (all)")
            return sorted_chats
        except Exception as e:
            print(f"Ошибка при получении чатов: {e}")
            return []

    @database_sync_to_async
    def get_chats_batch_by_index(self, start_index, end_index, search=None):
        user = self.scope['user']
        if isinstance(user, AnonymousUser):
            return []
        role = getattr(user, 'role', None)
        from django.db.models import Max, Q
        # Получаем обычные чаты
        if role == 'admin':
            chats_qs = Chat.objects.annotate(
                last_msg_date=Max('messages__created_at')
            )
        elif role in ['manager', 'senior_manager']:
            access = list(AccountAccess.objects.filter(user=user).values_list('account_user_id', 'account_platform'))
            access_qs = Q()
            if access:
                for user_id, platform in access:
                    access_qs |= Q(user_id=user_id, platform=platform)
            assigned_qs = Q(assigned_manager=user)
            chats_qs = Chat.objects.filter(access_qs | assigned_qs).annotate(
                last_msg_date=Max('messages__created_at')
            ).distinct()
        else:
            access = list(AccountAccess.objects.filter(user=user).values_list('account_user_id', 'account_platform'))
            access_qs = Q()
            if not access:
                chats_qs = Chat.objects.none()
            else:
                for user_id, platform in access:
                    access_qs |= Q(user_id=user_id, platform=platform)
                chats_qs = Chat.objects.filter(access_qs).annotate(
                    last_msg_date=Max('messages__created_at')
                )
        if search:
            search_norm = search.lower().replace('+7', '7').replace('8', '7', 1)
            chats_qs = chats_qs.filter(
                Q(name__icontains=search) |
                Q(user_id__icontains=search_norm) |
                Q(chat_id__icontains=search_norm)
            )
        chats_qs = chats_qs.order_by('-last_msg_date', '-id').only('id', 'chat_id', 'user_id', 'platform', 'name', 'user_url', 'ad_text', 'ad_price', 'ad_url', 'photo_url', 'is_verified_read', 'is_no_reply_needed')
        chats = list(chats_qs)
        chat_ids = [chat.id for chat in chats]
        last_messages = {m['chat_id']: m for m in Message.objects.filter(chat_id__in=chat_ids).order_by('chat_id', '-created_at').values('chat_id', 'text_content', 'created_at')}
        wa_numbers = [c.user_id for c in chats if c.platform == 'whatsapp']
        avito_ids = [c.user_id for c in chats if c.platform == 'avito']
        wa_names = {a.phone_number: a.name for a in WhatsAppAccount.objects.filter(phone_number__in=wa_numbers)} if wa_numbers else {}
        avito_names = {a.user_id: a.name for a in AvitoAccount.objects.filter(user_id__in=avito_ids)} if avito_ids else {}
        result = []
        for chat in chats:
            last_message_obj = last_messages.get(chat.id)
            last_message = last_message_obj['text_content'] if last_message_obj else ''
            last_message_date = last_message_obj['created_at'].isoformat() if last_message_obj and last_message_obj['created_at'] else ''
            if chat.platform == 'whatsapp':
                account_name = wa_names.get(chat.user_id, 'Без имени')
            elif chat.platform == 'avito':
                account_name = avito_names.get(chat.user_id, 'Без имени')
            elif chat.platform == 'vk':
                account_name = 'ВКонтакте'
            else:
                account_name = ''
            result.append({
                'id': int(chat.id),
                'chat_id': getattr(chat, 'chat_id', chat.id),
                'user_id': chat.user_id,
                'platform': chat.platform,
                'name': chat.name or '',
                'user_url': getattr(chat, 'user_url', ''),
                'ad_text': getattr(chat, 'ad_text', ''),
                'ad_price': getattr(chat, 'ad_price', ''),
                'ad_url': getattr(chat, 'ad_url', ''),
                'photo_url': getattr(chat, 'photo_url', ''),
                'is_verified_read': getattr(chat, 'is_verified_read', False),
                'is_no_reply_needed': getattr(chat, 'is_no_reply_needed', False),
                'account_name': account_name,
                'last_message': last_message,
                'last_message_date': last_message_date,
            })
        # VK чаты
        vk_chats = []
        if role == 'admin':
            vk_qs = VKChat.objects.all().only('id', 'chat_id', 'title', 'group_id', 'is_verified_read', 'is_no_reply_needed')
        else:
            vk_qs = VKChat.objects.filter(assigned_manager=user).only('id', 'chat_id', 'title', 'group_id', 'is_verified_read', 'is_no_reply_needed')
        vk_ids = [vk.id for vk in vk_qs]
        vk_last_msgs = {m['chat_id']: m for m in VKMessage.objects.filter(chat_id__in=vk_ids).order_by('chat_id', '-created_at').values('chat_id', 'text', 'created_at', 'is_read', 'is_outgoing', 'sender_name')}
        for vk_chat in vk_qs:
            last_message_obj = vk_last_msgs.get(vk_chat.id)
            last_message = last_message_obj['text'] if last_message_obj else ''
            last_message_date = last_message_obj['created_at'].isoformat() if last_message_obj and last_message_obj['created_at'] else ''
            chat_name = last_message_obj['sender_name'] if last_message_obj and last_message_obj['sender_name'] else (vk_chat.title or f"VK Chat {vk_chat.chat_id}")
            vk_chats.append({
                'id': f'vk_{vk_chat.id}',
                'chat_id': vk_chat.chat_id,
                'user_id': None,
                'platform': 'vk',
                'name': chat_name,
                'user_url': None,
                'ad_text': None,
                'ad_price': None,
                'ad_url': None,
                'photo_url': None,
                'is_verified_read': vk_chat.is_verified_read,
                'is_no_reply_needed': vk_chat.is_no_reply_needed,
                'account_name': 'ВКонтакте',
                'last_message': last_message,
                'last_message_date': last_message_date,
                'group_id': vk_chat.group_id,
                'is_last_message_read': not last_message_obj or last_message_obj['is_read'],
                'is_last_message_from_me': last_message_obj['is_outgoing'] if last_message_obj else False,
            })
        all_chats = result + vk_chats
        all_chats = sorted(all_chats, key=lambda c: (c['last_message_date'] is not None, c['last_message_date'] or ''), reverse=True)
        # Пагинация по итоговому списку
        offset = start_index - 1 if start_index > 0 else 0
        limit = end_index - start_index + 1 if end_index >= start_index else 50
        paginated = all_chats[offset:offset+limit]
        return paginated

    @database_sync_to_async
    def get_chat_messages(self, chat_id, offset=0, limit=50):
        # Проверяем, является ли это VK чатом
        if chat_id.startswith('vk_'):
            # Это VK чат, получаем сообщения из VKMessage
            vk_chat_id = chat_id.replace('vk_', '')
            try:
                vk_chat = VKChat.objects.get(id=vk_chat_id)
                total_count = VKMessage.objects.filter(chat=vk_chat).count()
                
                if offset == 0:
                    start = max(0, total_count - limit)
                    end = total_count
                else:
                    start = max(0, total_count - offset - limit)
                    end = total_count - offset
                
                messages_qs = VKMessage.objects.filter(chat=vk_chat).order_by('created_at')[start:end]
                result = []
                
                for m in messages_qs:
                    # Получаем вложения
                    atts = []
                    for att in m.attachments.all():
                        atts.append({
                            'type': att.type,
                            'media_url': att.url,
                            'vk_attachment_id': att.vk_attachment_id,
                            'extra': att.extra,
                        })
                    
                    # Определяем тип сообщения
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
                    
                    # Получаем данные отправителя
                    sender_data = None
                    if m.sender_name or m.sender_screen_name:
                        sender_data = {
                            'name': m.sender_name,
                            'screen_name': m.sender_screen_name,
                            'firstname': m.sender_name.split()[0] if m.sender_name else None,
                            'lastname': ' '.join(m.sender_name.split()[1:]) if m.sender_name and len(m.sender_name.split()) > 1 else None
                        }
                    
                    m_dict = {
                        'id': m.id,
                        'message_id': m.vk_message_id,
                        'chat_id': chat_id,
                        'from_me': m.is_outgoing,
                        'created_at': m.created_at.isoformat() if m.created_at else None,
                        'message_type': main_type,
                        'text_content': m.text,
                        'media_url': main_media_url,
                        'attachments': atts,
                        'is_read': m.is_read,
                        'sender': sender_data,
                        'is_edit': False,
                        'is_deleted': False,
                        'replied_message': None
                    }
                    result.append(m_dict)
                
                return {"messages": result, "totalCount": total_count}
            except VKChat.DoesNotExist:
                return {"messages": [], "totalCount": 0}
        else:
            # Обычный чат
            total_count = Message.objects.filter(chat_id=chat_id).count()
            # offset — сколько сообщений уже на фронте
            if offset == 0:
                # Первые 50 — последние 50 сообщений
                start = max(0, total_count - limit)
                end = total_count
            else:
                # Подгрузка: предыдущие 50
                start = max(0, total_count - offset - limit)
                end = total_count - offset
            messages_qs = Message.objects.filter(chat_id=chat_id).order_by('created_at')[start:end]
            result = []
            for m in messages_qs:
                m_dict = {
                    'id': m.id,
                    'message_id': m.message_id,
                    'chat_id': m.chat_id if hasattr(m, 'chat_id') else m.chat.id,
                    'from_me': m.from_me,
                    'created_at': m.created_at.isoformat() if m.created_at else None,
                    'message_type': m.message_type,
                    'text_content': m.text_content,
                    'media_url': m.media_url,
                    'is_read': m.is_read,
                    'sender': m.sender_id if m.sender_id else (m.sender.id if m.sender else None),
                    'is_edit': m.is_edit,
                    'is_deleted': m.is_deleted,
                    'replied_message': m.replied_message_id,
                }
                result.append(m_dict)
            return {"messages": result, "totalCount": total_count}

    @database_sync_to_async
    def get_chat_messages_count(self, chat_id):
        # Проверяем, является ли это VK чатом
        if chat_id.startswith('vk_'):
            vk_chat_id = chat_id.replace('vk_', '')
            try:
                vk_chat = VKChat.objects.get(id=vk_chat_id)
                return VKMessage.objects.filter(chat=vk_chat).count()
            except VKChat.DoesNotExist:
                return 0
        else:
            return Message.objects.filter(chat_id=chat_id).count()

    @database_sync_to_async
    def get_chats_with_messages_by_index(self, start_index, end_index):
        user = self.scope['user']
        if isinstance(user, AnonymousUser):
            print('[WS DEBUG] AnonymousUser, return []')
            return []
        role = getattr(user, 'role', None)
        offset = start_index - 1 if start_index > 0 else 0
        limit = end_index - start_index + 1 if end_index >= start_index else 50
        from django.db.models import Max
        if role == 'admin':
            chats_qs = Chat.objects.annotate(
                last_msg_date=Max('messages__created_at')
            ).order_by('-last_msg_date', '-id')
        elif role == 'senior_manager':
            from messaging.models import VKChat
            vk_chat_ids = list(VKChat.objects.filter(assigned_manager=user).values_list('chat_id', flat=True))
            access = list(AccountAccess.objects.filter(user=user).values_list('account_user_id', 'account_platform'))
            access_qs = Q()
            for user_id, platform in access:
                access_qs |= Q(user_id=user_id, platform=platform)
            access_chat_ids = list(Chat.objects.filter(access_qs).values_list('chat_id', flat=True)) if access else []
            all_chat_ids = set(vk_chat_ids) | set(access_chat_ids)
            chats_qs = Chat.objects.filter(chat_id__in=all_chat_ids).annotate(
                last_msg_date=Max('messages__created_at')
            ).order_by('-last_msg_date', '-id')
        else:
            access = list(AccountAccess.objects.filter(user=user).values_list('account_user_id', 'account_platform'))
            print(f'[WS DEBUG] user={user} id={getattr(user, "id", None)}, role={role}, access={access}, offset={offset}, limit={limit}')
            access_qs = Q()
            if not access:
                chats_qs = Chat.objects.none()
            else:
                for user_id, platform in access:
                    access_qs |= Q(user_id=user_id, platform=platform)
                chats_qs = Chat.objects.filter(access_qs).annotate(
                    last_msg_date=Max('messages__created_at')
                ).order_by('-last_msg_date', '-id')
        chats = list(chats_qs[offset:offset+limit])
        chat_ids = [chat.id for chat in chats]
        # Получаем только последние 50 сообщений для каждого чата
        all_messages = Message.objects.filter(chat_id__in=chat_ids).order_by('created_at').values()
        messages_by_chat = defaultdict(list)
        for m in all_messages:
            if 'created_at' in m and isinstance(m['created_at'], datetime):
                m['created_at'] = m['created_at'].isoformat()
            if 'updated_at' in m and isinstance(m['updated_at'], datetime):
                m['updated_at'] = m['updated_at'].isoformat()
            messages_by_chat[m['chat_id']].append(m)
        result = []
        for chat in chats:
            chat_messages = messages_by_chat.get(chat.id, [])[-50:]  # Только последние 50
            last_message_obj = chat_messages[-1] if chat_messages else None
            last_message = last_message_obj['text_content'] if last_message_obj and 'text_content' in last_message_obj else ''
            last_message_date = last_message_obj['created_at'] if last_message_obj and 'created_at' in last_message_obj else ''
            chat_dict = {
                'id': chat.id,
                'chat_id': getattr(chat, 'chat_id', chat.id),
                'user_id': chat.user_id,
                'platform': chat.platform,
                'name': chat.name or '',
                'user_url': getattr(chat, 'user_url', ''),
                'ad_text': getattr(chat, 'ad_text', ''),
                'ad_price': getattr(chat, 'ad_price', ''),
                'ad_url': getattr(chat, 'ad_url', ''),
                'photo_url': getattr(chat, 'photo_url', ''),
                'is_verified_read': getattr(chat, 'is_verified_read', False),
                'is_no_reply_needed': getattr(chat, 'is_no_reply_needed', False),
                'messages': chat_messages,
                'account_name': '',
                'last_message': last_message,
                'last_message_date': last_message_date,
            }
            if not chat_dict.get('chat_id'):
                chat_dict['chat_id'] = chat.id
            result.append(chat_dict)
        print('[WS DEBUG] Ответ для фронта:', json.dumps(result)[:1000])
        return result

    @database_sync_to_async
    def get_all_messages_for_chat(self, chat_id):
        messages = Message.objects.filter(chat_id=chat_id).order_by('created_at').values()
        for m in messages:
            if 'created_at' in m and isinstance(m['created_at'], datetime):
                m['created_at'] = m['created_at'].isoformat()
            if 'updated_at' in m and isinstance(m['updated_at'], datetime):
                m['updated_at'] = m['updated_at'].isoformat()
        return list(messages)