from django.contrib import admin
from .models import AvitoAccount, WhatsAppAccount
from .forms import AvitoAccountForm
from django.db import models
from django.utils.safestring import mark_safe
from django.utils.html import format_html
from django.urls import reverse, path
from django.http import HttpResponse
from django.template.response import TemplateResponse
from django.shortcuts import get_object_or_404
import requests
import os

@admin.register(AvitoAccount)
class AvitoAccountAdmin(admin.ModelAdmin):
    form = AvitoAccountForm
    list_display = ("name", "client_id", "is_active", "avito_webhook_activated", "workplace")
    search_fields = ("name", "workplace")
    list_filter = ("is_active", "workplace")
    readonly_fields = ("access_token", "token_expires_at", "user_id", "user_url")
    fieldsets = (
        ('Основная информация', {
            'fields': ('name', "workplace", 'client_id', 'client_secret', 'is_active')
        }),
        ('Информация о токене', {
            'fields': ('access_token', 'token_expires_at'),
            'classes': ('collapse',),
        }),
        ('Дополнительная информация', {
            'fields': ('user_id', 'user_url', 'avito_webhook_activated'),
            'classes': ('collapse',),
        })
    )

    def has_delete_permission(self, request, obj=None):
        return True

    formfield_overrides = {
        models.CharField: {"help_text": mark_safe((
            'Вы можете получить его по <a href="https://www.avito.ru/professionals/api"'
            'target="_blank" style="color: red; font-weight: bold;">'
            'этой ссылке</a>.'
        ))},
    }

@admin.register(WhatsAppAccount)
class WhatsAppAccountAdmin(admin.ModelAdmin):
    class Media:
        js = (
            'https://cdnjs.cloudflare.com/ajax/libs/qrcodejs/1.0.0/qrcode.min.js',
            'whatsapp/generate_qr.js'
        )

    list_display = ('name', 'phone_number', 'is_active', 'is_connected', 'updated_at', 'qr_code_link', "workplace")
    list_filter = ('is_active', 'is_connected', "workplace")
    search_fields = ('name', 'phone_number', "workplace")
    readonly_fields = ('created_at', 'updated_at', 'qr_code_display')
    fieldsets = (
        (None, {
            'fields': ('name', "workplace" , 'phone_number', 'is_active', 'is_connected')
        }),
        ('QR-код', {
            'fields': ('qr_code_display',),
        }),
        ('Даты', {
            'fields': ('created_at', 'updated_at'),
        }),
    )

    def get_urls(self):
        urls = super().get_urls()
        custom_urls = [
            path(
                '<int:account_id>/qr-code/',
                self.admin_site.admin_view(self.qr_code_view),
                name='whatsappaccount-qr-code',
            ),
            path(
                '<int:account_id>/generate-qr/',
                self.admin_site.admin_view(self.generate_qr_view),
                name='whatsappaccount-generate-qr',
            ),
        ]
        return custom_urls + urls

    def qr_code_link(self, obj):
        if not obj.pk:
            return "Сначала сохраните"
        if obj.qr_code:
            return format_html(
                '<a href="{}" target="_blank">Показать QR-код</a>',
                reverse('admin:whatsappaccount-qr-code', args=[obj.pk])
            )
        return format_html(
            '<a href="{}" class="button">Сгенерировать QR-код</a>',
            reverse('admin:whatsappaccount-generate-qr', args=[obj.pk])
        )

    def qr_code_display(self, obj):
        if not obj.pk:
            return "Сначала сохраните, чтобы увидеть QR-код"
        if not obj.pk:  # If the account is being created
            return format_html(
                '<p>QR-код будет доступен после создания аккаунта</p>'
            )
        if obj.qr_code:
            print(obj.qr_code)
            return format_html(
                '<div id="qrcode" style="width: 250px; height: 250px;"></div>'
                '<script>'
                'new QRCode(document.getElementById("qrcode"), "{}");'
                '</script>'
                '<br><a href="{}" class="button">Обновить QR-код</a>',
                obj.qr_code,
                reverse('admin:whatsappaccount-generate-qr', args=[obj.pk])
            )
        return format_html(
            '<a href="{}" class="button">Сгенерировать QR-код</a>',
            reverse('admin:whatsappaccount-generate-qr', args=[obj.pk])
        )

    qr_code_link.short_description = 'QR-код'

    qr_code_display.short_description = 'QR-код для авторизации'

    def qr_code_view(self, request, account_id):
        account = get_object_or_404(WhatsAppAccount, pk=account_id)
        if not account.qr_code:
            return HttpResponse("QR-код не сгенерирован")
        
        context = {
            'title': f'QR-код для авторизации WhatsApp аккаунта {account.phone_number}',
            'account': account,
            'qr_code': account.qr_code,
            'opts': WhatsAppAccount._meta,
        }
        return TemplateResponse(request, 'admin/accounts/whatsappaccount/qr_code.html', context)

    def generate_qr_view(self, request, account_id):
        account = get_object_or_404(WhatsAppAccount, pk=account_id)
        
        # Отправляем запрос на генерацию QR-кода через WebSocket
        # Это упрощенная версия, в реальном приложении нужно использовать WebSocket клиент
        try:
            print(f"Отправляем запрос на генерацию QR-кода для {account.phone_number}")
            GENERATE_QR_URL = os.getenv('GENERATE_QR_URL', 'http://pleasingly-harmless-mare.cloudpub.ru/generate-qr')
            # Отправляем HTTP запрос на локальный сервер WhatsApp для генерации QR-кода
            response = requests.post(GENERATE_QR_URL, json={
                'phone_number': account.phone_number
            })
            if response.status_code == 200:
                message = "Запрос на генерацию QR-кода отправлен успешно. Обновите страницу через несколько секунд."
            else:
                message = f"Ошибка при отправке запроса: {response.text}"
        except Exception as e:
            message = f"Ошибка: {str(e)}"
        
        self.message_user(request, message)
        
        return HttpResponse("""
        <script>
            setTimeout(function() {
                window.location.href = window.location.href.replace('/generate-qr/', '');
            }, 3000);
        </script>
        Перенаправление...
        """)

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        # Передаем информацию для WebSocket через JavaScript (данные динамически отправляются на клиент)
        self.message_user(
            request,
            mark_safe(f"""
                Сейчас QR-код появится на экране
                <div id="qr-code-alert" data-phone-number="{obj.phone_number}"></div>
            """),
            level='info'
        )

