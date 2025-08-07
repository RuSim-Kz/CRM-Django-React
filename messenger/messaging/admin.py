from django.contrib import admin
from .models import Chat, Message, VKIntegration, VKMessage, PinChat
from django.db.models import Count
from django.utils.html import format_html
from django.urls import reverse
from django.http import HttpResponseRedirect
from django.contrib import messages
import subprocess
import os
import json
import time
import requests
import datetime
from django.conf import settings

@admin.action(description="Удалить чаты без сообщений")
def delete_empty_chats(modeladmin, request, queryset):
    empty_chats = queryset.annotate(msg_count=Count('messages')).filter(msg_count=0)
    count = empty_chats.count()
    empty_chats.delete()
    modeladmin.message_user(request, f"Удалено {count} чатов без сообщений.")

@admin.action(description="Запустить VK LongPoll бота")
def start_vk_bot(modeladmin, request, queryset):
    # Гарантируем, что logs существует
    logs_dir = os.path.join(settings.BASE_DIR, 'logs')
    if not os.path.exists(logs_dir):
        os.makedirs(logs_dir)
    launcher_log_path = os.path.join(logs_dir, 'vk_admin_launcher.log')
    def log_launcher(msg):
        try:
            with open(launcher_log_path, 'a', encoding='utf-8') as f:
                f.write(f"[{datetime.datetime.now().isoformat()}] {msg}\n")
        except Exception as e:
            print(f"[admin] Ошибка записи в vk_admin_launcher.log: {e}")
    for integration in queryset:
        try:
            bot_config = {
                'GROUP_ID': integration.group_id,
                'ACCESS_TOKEN': integration.access_token,
                'CRM_URL': f"{request.scheme}://{request.get_host()}/api/vk/standalone/"
            }
            # Новый путь к файлу бота
            bot_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'vk_longpoll_standalone.js')
            bot_file = os.path.abspath(bot_file)
            log_launcher(f"Попытка запуска бота для group_id={integration.group_id}, bot_file={bot_file}, CRM_URL={bot_config['CRM_URL']}")
            log_file_path = os.path.join(logs_dir, f'vk_longpoll_{integration.group_id}.log')
            # Явно создаём лог-файл, если его нет
            try:
                with open(log_file_path, 'a', encoding='utf-8') as f:
                    f.write(f"[{datetime.datetime.now().isoformat()}] === Запуск VK LongPoll бота через админку ===\n")
            except Exception as e:
                log_launcher(f"Ошибка создания лог-файла {log_file_path}: {e}")
            if os.path.exists(bot_file):
                env = os.environ.copy()
                env['GROUP_ID'] = str(integration.group_id)
                env['ACCESS_TOKEN'] = integration.access_token
                env['CRM_URL'] = bot_config['CRM_URL']
                print(f"[admin] Запуск VK LongPoll бота для группы {integration.group_id} с CRM_URL={env['CRM_URL']}")
                log_launcher(f"ENV: GROUP_ID={env['GROUP_ID']} ACCESS_TOKEN={env['ACCESS_TOKEN'][:8]}... CRM_URL={env['CRM_URL']}")
                process = subprocess.Popen(
                    ['node', bot_file],
                    env=env,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE
                )
                time.sleep(2)
                if process.poll() is not None and process.returncode != 0:
                    out, err = process.communicate()
                    err_msg = err.decode('utf-8')
                    log_launcher(f"Ошибка запуска бота для group_id={integration.group_id}: {err_msg}")
                    # Явно пишем ошибку в лог-файл бота
                    with open(log_file_path, 'a', encoding='utf-8') as f:
                        f.write(f"[{datetime.datetime.now().isoformat()}] Ошибка запуска: {err_msg}\n")
                    messages.error(request, f"Ошибка запуска бота для группы {integration.group_id}: {err_msg}")
                else:
                    log_launcher(f"VK LongPoll бот для группы {integration.group_id} запущен (PID: {process.pid})")
                    with open(log_file_path, 'a', encoding='utf-8') as f:
                        f.write(f"[{datetime.datetime.now().isoformat()}] VK LongPoll бот запущен (PID: {process.pid})\n")
                    messages.success(request, f"VK LongPoll бот для группы {integration.group_id} запущен (PID: {process.pid})")
            else:
                log_launcher(f"Файл бота не найден: {bot_file}")
                with open(log_file_path, 'a', encoding='utf-8') as f:
                    f.write(f"[{datetime.datetime.now().isoformat()}] Файл бота не найден: {bot_file}\n")
                messages.error(request, f"Файл бота не найден: {bot_file}")
        except Exception as e:
            log_launcher(f"Ошибка запуска бота для group_id={integration.group_id}: {str(e)}")
            log_file_path = os.path.join(logs_dir, f'vk_longpoll_{integration.group_id}.log')
            with open(log_file_path, 'a', encoding='utf-8') as f:
                f.write(f"[{datetime.datetime.now().isoformat()}] Ошибка запуска: {str(e)}\n")
            messages.error(request, f"Ошибка запуска бота для группы {integration.group_id}: {str(e)}")

@admin.action(description="Проверить токен VK")
def test_vk_token(modeladmin, request, queryset):
    for integration in queryset:
        try:
            # Проверяем токен через VK API
            params = {
                'access_token': integration.access_token,
                'v': '5.199'
            }
            response = requests.get('https://api.vk.com/method/groups.getById', params=params)
            data = response.json()
            
            if 'error' in data:
                messages.error(request, f"Ошибка токена для группы {integration.group_id}: {data['error'].get('error_msg', 'Неизвестная ошибка')}")
            else:
                group_info = data.get('response', [{}])[0]
                messages.success(request, f"Токен для группы {integration.group_id} валиден. Название группы: {group_info.get('name', 'Неизвестно')}")
                
        except Exception as e:
            messages.error(request, f"Ошибка проверки токена для группы {integration.group_id}: {str(e)}")

@admin.register(Chat)
class ChatAdmin(admin.ModelAdmin):
    list_display = ('chat_id', 'user_id', 'platform', 'name')
    actions = [delete_empty_chats]
    def has_change_permission(self, request, obj=None):
        return True

    def has_add_permission(self, request):
        return True

    def has_delete_permission(self, request, obj=None):
        return True
    
@admin.register(Message)
class MessageAdmin(admin.ModelAdmin):
    list_display = ("chat", "message_id", 'message_type')

    def has_change_permission(self, request, obj=None):
        return True

    def has_add_permission(self, request):
        return True

    def has_delete_permission(self, request, obj=None):
        return True

@admin.register(VKIntegration)
class VKIntegrationAdmin(admin.ModelAdmin):
    list_display = ('id', 'user', 'group_id', 'access_token_preview', 'created_at', 'updated_at', 'status', 'longpoll_status')
    list_filter = ('user', 'created_at', 'updated_at')
    search_fields = ('group_id', 'user__username', 'user__email')
    readonly_fields = ('created_at', 'updated_at')
    actions = [start_vk_bot, test_vk_token]
    
    fieldsets = (
        ('Основная информация', {
            'fields': ('user', 'group_id', 'access_token')
        }),
        ('Дополнительные токены', {
            'fields': ('refresh_token', 'device_id', 'token_expires'),
            'classes': ('collapse',)
        }),
        ('Callback API', {
            'fields': ('confirmation_code',),
            'classes': ('collapse',)
        }),
        ('Системная информация', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )
    
    def access_token_preview(self, obj):
        if obj.access_token:
            return f"{obj.access_token[:20]}...{obj.access_token[-10:]}"
        return "Не установлен"
    access_token_preview.short_description = "Access Token"
    
    def status(self, obj):
        try:
            params = {
                'access_token': obj.access_token,
                'v': '5.199'
            }
            response = requests.get('https://api.vk.com/method/groups.getById', params=params, timeout=5)
            data = response.json()
            
            if 'error' in data:
                return format_html('<span style="color: red;">❌ Ошибка</span>')
            else:
                return format_html('<span style="color: green;">✅ Активен</span>')
        except:
            return format_html('<span style="color: orange;">⚠️ Неизвестно</span>')
    status.short_description = "Статус"
    
    def longpoll_status(self, obj):
        try:
            # Новый путь: messenger/logs/vk_longpoll_<group_id>.log
            base_dir = os.path.dirname(os.path.abspath(__file__))
            logs_dir = os.path.join(base_dir, '..', 'logs')
            log_path = os.path.join(logs_dir, f'vk_longpoll_{obj.group_id}.log')
            log_path = os.path.abspath(log_path)
            if os.path.exists(log_path):
                mtime = os.path.getmtime(log_path)
                last_mod = datetime.datetime.fromtimestamp(mtime)
                now = datetime.datetime.now()
                if (now - last_mod).total_seconds() < 120:
                    return format_html('<span style="color:green;font-weight:bold">Активен</span>')
                with open(log_path, 'r', encoding='utf-8') as f:
                    lines = f.readlines()
                    for line in lines[-40:]:
                        if any(s in line for s in [
                            'LongPoll started', 'Listening for events', 'Started polling', 'Polling started', 'Connected', 'Подключение к VK LongPoll серверу']):
                            return format_html('<span style="color:green;font-weight:bold">Активен</span>')
            return format_html('<span style="color:red;font-weight:bold">Не запущен</span>')
        except Exception as e:
            return format_html('<span style="color:gray">Ошибка: {}</span>', str(e))
    longpoll_status.short_description = "Статус LongPoll бота"
    
    def save_model(self, request, obj, form, change):
        # Генерируем confirmation code если его нет
        if not obj.confirmation_code:
            import secrets
            obj.confirmation_code = secrets.token_hex(16)
        super().save_model(request, obj, form, change)

    class Meta:
        verbose_name = 'VK аккаунт'
        verbose_name_plural = 'Аккаунты сервисов'

admin.site.unregister(VKIntegration)
admin.site.register(VKIntegration, VKIntegrationAdmin)

@admin.register(VKMessage)
class VKMessageAdmin(admin.ModelAdmin):
    list_display = ('vk_message_id', 'chat', 'sender_id', 'text_preview', 'is_outgoing', 'is_read', 'created_at')
    list_filter = ('is_outgoing', 'is_read', 'created_at', 'chat__group_id')
    search_fields = ('vk_message_id', 'sender_id', 'text', 'chat__title')
    readonly_fields = ('created_at',)
    
    def text_preview(self, obj):
        if obj.text:
            return obj.text[:50] + "..." if len(obj.text) > 50 else obj.text
        return "Нет текста"
    text_preview.short_description = "Текст"
    
    fieldsets = (
        ('Основная информация', {
            'fields': ('vk_message_id', 'chat', 'sender_id', 'text')
        }),
        ('Статус', {
            'fields': ('is_outgoing', 'is_read')
        }),
        ('Вложения', {
            'fields': ('attachments',),
            'classes': ('collapse',)
        }),
        ('Системная информация', {
            'fields': ('created_at',),
            'classes': ('collapse',)
        }),
    )