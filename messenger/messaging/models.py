from django.db import models
from django.utils import timezone
from management.models import User
from django.contrib.auth import get_user_model
from django.db.models import Max
from django.db import transaction, DatabaseError
import time

User = get_user_model()

#Так как расчет идет на то, что все сообщения будут унифицированы для удобства, создаем просто модель Чата и Сообщения
class Chat(models.Model):
    chat_id = models.CharField(max_length=255,verbose_name="Идентификатор чата")
    user_id = models.CharField(max_length=255,verbose_name="Идентификатор пользователя") # Формально связи с аккаунтами сервисов нет 
    platform = models.CharField(max_length=50, choices=[
        ('avito', 'Авито'),
        ('whatsapp', 'WhatsApp')
    ], verbose_name="Платформа")
    name = models.CharField(max_length=255,unique=False,verbose_name="Название чата")

    user_url = models.CharField(max_length=255,unique=False,null=True,verbose_name="Ссылка на пользователя") # В контексте авито
    ad_text = models.CharField(max_length=255,unique=False,null=True,verbose_name="Текст объявления") # В контексте авито
    ad_price = models.FloatField(unique=False,null=True,verbose_name="Цена в объявлении") # В контексте авито
    ad_url = models.CharField(max_length=255,unique=False,null=True,verbose_name="Ссылка на объявление") # В контексте авито
    photo_url = models.TextField(blank=True, null=True, verbose_name="Фото профиля")
    is_verified_read = models.BooleanField(default=False, verbose_name="Прочитано проверкой")
    is_no_reply_needed = models.BooleanField(default=False, verbose_name="Не требует ответа")
    index = models.PositiveIntegerField(default=1, db_index=True, verbose_name="Порядковый номер чата")
    assigned_manager = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='assigned_chats', verbose_name='Назначенный менеджер')
    class Meta:
        unique_together = ('chat_id', 'user_id', 'platform')
        verbose_name = "Чат"
        verbose_name_plural = "Чаты"
    
    def __str__(self):
        platform_display = dict(self._meta.get_field('platform').choices).get(self.platform, self.platform)
        return f"Чат {platform_display}: {self.chat_id}"

    @staticmethod
    def reindex_chats():
        chats = Chat.objects.annotate(
            last_message_date=Max('messages__created_at')
        ).order_by('-last_message_date', '-id')
        for idx, chat in enumerate(chats, start=1):
            chat.index = idx
            chat.save(update_fields=['index'])

class Message(models.Model):
    message_id = models.TextField(verbose_name='Идентификатор сообщения')
    chat = models.ForeignKey(Chat, on_delete=models.CASCADE, related_name='messages', verbose_name="Чат")
    from_me = models.BooleanField(default=False, verbose_name='От меня?')
    created_at = models.DateTimeField(default=timezone.now, verbose_name="Время отправки")
    message_type = models.CharField(
    max_length=50,
    choices=[
        ('text', 'Текст'),
        ('image', 'Изображение'),
        ('video', 'Видео'),
        ('audio', 'Аудио'),
        ('file', 'Файл')
    ],
    verbose_name="Тип сообщения"
    )
    text_content = models.TextField(blank=True, null=True, verbose_name="Текст сообщения")
    media_url = models.CharField(blank=True, null=True, verbose_name="Ссылка на медиафайл", max_length=1024)
    is_read = models.BooleanField(default=True, verbose_name="Прочитано?")
    sender = models.ForeignKey(User, blank=True, null=True, verbose_name="Отправитель", on_delete=models.SET_NULL)
    is_edit = models.BooleanField(default=False, verbose_name="Изменено?")
    is_deleted = models.BooleanField(default=False, verbose_name="Удалено?")
    replied_message = models.ForeignKey('self',on_delete=models.SET_NULL,blank=True,null=True,related_name='replies',verbose_name='Сообщение, на которое идет ответ')
    class Meta:
        verbose_name = "Сообщение"
        verbose_name_plural = "Сообщения"

    def __str__(self):
        return f'Сообщение в чате {self.chat.name} - Тип сообщения {self.message_type}'
    
    def save(self, *args, **kwargs):
        save_with_retry = self._save_with_retry
        save_with_retry(*args, **kwargs)

    def _save_with_retry(self, *args, **kwargs):
        max_retries = 3
        for attempt in range(max_retries):
            try:
                with transaction.atomic():
                    super(Message, self).save(*args, **kwargs)
                return
            except DatabaseError as e:
                if 'Deadlock found' in str(e):
                    time.sleep(0.1 * (attempt + 1))
                    continue
                raise
        raise Exception("Max retries reached for saving Message due to deadlock")

class PinChat(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, verbose_name= "Пользователь")
    chat = models.ForeignKey(Chat, on_delete=models.CASCADE, verbose_name= "Чат")

    def __str__(self):
        return f"{self.user} - {self.chat}"

class VKIntegration(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='vk_integrations', verbose_name='Пользователь')
    group_id = models.CharField(max_length=32, verbose_name='ID группы VK')
    access_token = models.CharField(max_length=512, verbose_name='Access Token VK')
    refresh_token = models.CharField(max_length=512, verbose_name='Refresh Token VK', blank=True)
    device_id = models.CharField(max_length=128, verbose_name='Device ID', blank=True)
    token_expires = models.DateTimeField(null=True, blank=True, verbose_name='Время истечения токена')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='Создано')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='Обновлено')
    confirmation_code = models.CharField(max_length=64, blank=True, null=True, verbose_name='Код подтверждения VK Callback API')

    class Meta:
        verbose_name = 'VK аккаунт'
        verbose_name_plural = 'VK аккаунты'

class VKChat(models.Model):
    chat_id = models.CharField(max_length=64, verbose_name='peer_id из VK')
    group_id = models.CharField(max_length=32, verbose_name='ID группы VK')
    title = models.CharField(max_length=255, blank=True, verbose_name='Название чата')
    assigned_manager = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='vk_chats', verbose_name='Назначенный менеджер')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='Создано')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='Обновлено')
    is_verified_read = models.BooleanField(default=False, verbose_name="Прочитано проверкой")
    is_no_reply_needed = models.BooleanField(default=False, verbose_name="Не требует ответа")

    class Meta:
        unique_together = ('chat_id', 'group_id')
        verbose_name = 'VK чат'
        verbose_name_plural = 'VK чаты'

class VKMessage(models.Model):
    chat = models.ForeignKey(VKChat, on_delete=models.CASCADE, related_name='messages', verbose_name='Чат VK')
    sender_id = models.CharField(max_length=64, verbose_name='ID отправителя')
    text = models.TextField(blank=True, verbose_name='Текст сообщения')
    vk_message_id = models.CharField(max_length=64, unique=True, verbose_name='ID сообщения VK')
    is_outgoing = models.BooleanField(default=False, verbose_name='Исходящее')
    created_at = models.DateTimeField(verbose_name='Время создания')
    attachments = models.ManyToManyField('VKAttachment', blank=True, verbose_name='Вложения')
    is_read = models.BooleanField(default=False, verbose_name='Прочитано')
    sender_name = models.CharField(max_length=255, blank=True, null=True, verbose_name='Имя отправителя VK')
    sender_screen_name = models.CharField(max_length=255, blank=True, null=True, verbose_name='Ник отправителя VK')

    class Meta:
        verbose_name = 'VK сообщение'
        verbose_name_plural = 'VK сообщения'

class VKAttachment(models.Model):
    type = models.CharField(max_length=32, verbose_name='Тип вложения')
    url = models.URLField(max_length=1024, verbose_name='URL вложения')
    vk_attachment_id = models.CharField(max_length=128, blank=True, verbose_name='ID вложения VK')
    extra = models.JSONField(default=dict, blank=True, verbose_name='Дополнительно')

    class Meta:
        verbose_name = 'Вложение VK'
        verbose_name_plural = 'Вложения VK'

class PinVKChat(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, verbose_name="Пользователь")
    chat_id = models.CharField(max_length=64, verbose_name="peer_id из VK")
    group_id = models.CharField(max_length=32, verbose_name="ID группы VK")

    class Meta:
        unique_together = ("user", "chat_id", "group_id")
        verbose_name = "Закреплённый VK чат"
        verbose_name_plural = "Закреплённые VK чаты"

    def __str__(self):
        return f"{self.user} - VK {self.chat_id} (group {self.group_id})"