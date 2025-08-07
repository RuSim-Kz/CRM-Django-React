from django.db import models
from django.utils.timezone import now, timedelta
from django_cryptography.fields import encrypt
import requests
from django.conf import settings
from management.models import WorkPlace

class AvitoAccount(models.Model):
    name = models.CharField(max_length=255, unique=True, verbose_name="Название аккаунта Авито")
    workplace = models.ForeignKey(WorkPlace, on_delete=models.SET_NULL, verbose_name="Рабочая точка", blank=True, null=True)
    client_id = models.CharField(max_length=255, verbose_name='Client ID')
    client_secret = encrypt(models.CharField(max_length=255))
    access_token = encrypt(models.TextField(blank=True, null=True)) 
    token_expires_at = models.DateTimeField(blank=True, null=True)
    is_active = models.BooleanField(default=True, verbose_name = 'Активен')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    user_id = models.CharField(max_length=255, null=True, unique=True)
    user_url = models.TextField(null=True)
    avito_webhook_activated = models.BooleanField(default=False, verbose_name="Вебхук активирован")
    class Meta:
        verbose_name = "Аккаунт Авито"
        verbose_name_plural = "Аккаунты Авито"

    def __str__(self):
        return f"{self.name} ({self.client_id})"

    def is_token_expired(self):
        """
        Проверяет, истек ли токен или пора ли его обновлять (за 12 часов до истечения).
        """
        if not self.token_expires_at:
            return True
        return now() >= self.token_expires_at - timedelta(hours=12)

    def request_access_token(self):
        """
        Запрос на access_token, расчет идет на то, что работа без refresh_token будет только через наше приложение
        В будущем можно будет поменять логику и работать с refresh_token
        """
        url = "https://api.avito.ru/token"
        data = {
            "grant_type": "client_credentials",
            "client_id": self.client_id,
            "client_secret": self.client_secret,
        }
        headers = {
            "Content-Type": "application/x-www-form-urlencoded"
        }

        response = requests.post(url, data=data, headers=headers)
        if response.status_code == 200:
            token_data = response.json()
            self.access_token = token_data.get("access_token")
            # По документации токен живет 24 часа
            self.token_expires_at = now() + timedelta(hours=24) 
            self.save()
            return self.access_token, self.token_expires_at
        else:
            return False, False

    def request_user_id_user_url(self):
        """
        Запрос на user_id, еще есть Название аккаунта, почта, телефоны.
        """
        url = 'https://api.avito.ru/core/v1/accounts/self'
        headers = {
            'Authorization': f'Bearer {self.access_token}',
            'Content-Type': 'application/json',
        }
        response = requests.get(url, headers=headers)
        if response.status_code == 200:
            response_data = response.json()
            self.user_id = response_data.get("id")
            self.user_url = response_data.get("profile_url")
            self.save()
            print(f"Получены url и id профиля {self.name}")
            return True
        else:
            print(f"Ошибка при получении url и id профиля для {self.name}: {response.text}")
            return False       


    def activate_avito_webhook(self):
        """
        Активируем вебхук на Авито на сообщения и заказы
        """
        url = 'https://api.avito.ru/messenger/v3/webhook'
        headers = {
            'Authorization': f'Bearer {self.access_token}',
            'Content-Type': 'application/json',
        }
        data = {
            "url": f"https://{settings.HOSTNAME}/api/avito/webhook/"
        }
        try:
            # Пытаемся активировать вебхук
            response = requests.post(url, headers=headers, json=data)
            if response.status_code == 200:
                self.avito_webhook_activated = True
                self.save()
                print(f"Вебхук успешно активирован для аккаунта {self.name}: {response.status_code} - {response.text}")
                return True
            else:
                error_message = response.text
                print(f"Ошибка активации вебхука для аккаунта {self.name}: {response.status_code} - {error_message}")
                
                # Проверяем токен
                token_check_url = 'https://api.avito.ru/core/v1/accounts/self'
                token_check_response = requests.get(token_check_url, headers=headers)
                print(f"Проверка токена: {token_check_response.status_code} - {token_check_response.text}")
                
                return False
        except Exception as e:
            print(f"Ошибка при активации вебхука для аккаунта {self.name}: {str(e)}")
            return False

        
    def save(self, *args, **kwargs):
        if not self.access_token:
            self.request_access_token()
        if not self.user_id:
            self.request_user_id_user_url()
        #Если не активирован веб-хук, активируем
        if not self.avito_webhook_activated:
            self.activate_avito_webhook()
        super().save(*args, **kwargs)

class WhatsAppAccount(models.Model):
    name = models.CharField(max_length=255, verbose_name="Название аккаунта")
    workplace = models.ForeignKey(WorkPlace, on_delete=models.SET_NULL, verbose_name="Рабочая точка", blank=True, null=True)
    phone_number = models.CharField(
        max_length=15, 
        unique=True, 
        verbose_name="Номер телефона"
    )
    qr_code = models.TextField(blank=True, null=True, verbose_name="QR-код для авторизации")
    is_active = models.BooleanField(default=False, verbose_name="Активен")
    is_connected = models.BooleanField(default=False, verbose_name="Подключен")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Создано")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="Обновлено")

    class Meta:
        verbose_name = "Аккаунт WhatsApp"
        verbose_name_plural = "Аккаунты WhatsApp"

    def __str__(self):
        return f"{self.name} ({self.phone_number})"