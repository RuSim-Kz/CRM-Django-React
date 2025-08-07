from django import forms
from django.contrib.auth.forms import ReadOnlyPasswordHashField
from .models import User, UserTemplates


class UserCreationForm(forms.ModelForm):
    password1 = forms.CharField(
        label="Пароль",
        widget=forms.PasswordInput(render_value=True)
    )
    password2 = forms.CharField(
        label="Повторите пароль",
        widget=forms.PasswordInput(render_value=True)
    )

    class Meta:
        model = User
        fields = ("username", "lastname", "firstname", "middlename", "phone_number", "role")
        widgets = {
            'role': forms.Select(choices=[
                ("admin", "Администратор"),
                ("manager", "Менеджер"),
                ("senior_manager", "Старший менеджер"),
                ("verifier", "Проверка"),
            ])
        }

    class Media:
        js = ["admin/js/password_toggle.js"]
    def clean_password2(self):
        password1 = self.cleaned_data.get("password1")
        password2 = self.cleaned_data.get("password2")
        if password1 and password2 and password1 != password2:
            raise forms.ValidationError("Пароли не совпадают")
        return password2

    def save(self, commit=True):
        user = super().save(commit=False)
        user.set_password(self.cleaned_data["password1"])
        if commit:
            user.save()
        return user

class UserChangeForm(forms.ModelForm):
    password = ReadOnlyPasswordHashField(label="Пароль")

    class Meta:
        model = User
        fields = (
            "username", "password", "lastname", "firstname", "middlename",
            "phone_number", "role", "is_active", "is_staff", "is_superuser"
        )
        widgets = {
            'role': forms.Select(choices=[
                ("admin", "Администратор"),
                ("manager", "Менеджер"),
                ("senior_manager", "Старший менеджер"),
                ("verifier", "Проверка"),
            ])
        }

class UserTemplatesForm(forms.ModelForm):
    upload_file = forms.FileField(required=False, label="Загрузить файл")

    class Meta:
        model = UserTemplates
        fields = ['name', 'text', 'upload_file']