from django import forms
from .models import AvitoAccount

class AvitoAccountForm(forms.ModelForm):
    class Meta:
        model = AvitoAccount
        fields = ['name','client_id', 'client_secret', 'is_active', 'access_token', 'token_expires_at', 'user_id', 'user_url']

    name = forms.CharField(label="Название аккаунта Авито", help_text="Будет фигурировать в чате с клиентом")
    client_secret = forms.CharField(label="Client Secret",help_text=(
            'Вы можете получить его по <a href="https://developers.avito.ru/applications" '
            'target="_blank" style="color: red; font-weight: bold;">'
            'этой ссылке</a>.'
        ))
    is_active = forms.BooleanField(label="Активен?", help_text="Будет фигурировать в обновлении токенов, отображении сообщений")
    client_id = forms.CharField(label="Client ID", help_text=( 
            'Вы можете получить его по <a href="https://developers.avito.ru/applications" '
            'target="_blank" style="color: red; font-weight: bold;">'
            'этой ссылке</a>.'
            ))
