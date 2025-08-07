from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from .models import User, WorkPlace, UserTemplates
from .forms import UserCreationForm, UserChangeForm, UserTemplatesForm
from django.contrib.auth.models import Group
from django.core.files.storage import default_storage
from django.utils.html import format_html

@admin.register(User)
class UserAdmin(BaseUserAdmin):
    form = UserChangeForm
    add_form = UserCreationForm

    list_display = ("username", "lastname", "firstname", "role", "is_staff", "is_active", "workplace")
    list_filter = ("role", "is_staff", "is_superuser", "is_active", "workplace")
    readonly_fields = ("created_at",)
    fieldsets = (
        (None, {"fields": ("username", "password")}),
        ("Личная информация", {"fields": ("lastname", "firstname", "middlename", "phone_number", "workplace")}),
        ("Роли и права", {
            "fields": (
                "role",
                "is_active",
                "is_staff",
                "is_superuser",
                "user_permissions",
            )
        }),
        ("Даты", {"fields": ("last_login", "created_at")}),
    )

    add_fieldsets = (
        (None, {
            "classes": ("wide",),
            "fields": (
                "username",
                "lastname",
                "firstname",
                "middlename",
                "phone_number",
                "workplace",
                "role",
                "password1",
                "password2",
                "is_staff", 
                "is_active",
            ),
        }),
    )

    def get_form(self, request, obj=None, **kwargs):
        form = super().get_form(request, obj, **kwargs)
        
        if not request.user.is_superuser:
            form.base_fields['is_staff'].disabled = True
            form.base_fields['is_superuser'].disabled = True
            
        return form

    def save_model(self, request, obj, form, change):
        if request.user.is_superuser and obj.role == 'admin':
            obj.is_staff = True
        super().save_model(request, obj, form, change)

@admin.register(WorkPlace)
class WorkPlaceAdmin(admin.ModelAdmin):
    list_display = ("name",)
    search_fields = ("name",)


@admin.register(UserTemplates)
class UserTemplatesAdmin(admin.ModelAdmin):
    form = UserTemplatesForm
    list_display = ['name', 'attachment_link']  # ← показываем в списке

    def save_model(self, request, obj, form, change):
        uploaded_file = form.cleaned_data.get('upload_file')
        if uploaded_file:
            directory = "private/management"
            filename = uploaded_file.name
            file_path = f"{directory}/{filename}"
            saved_path = default_storage.save(file_path, uploaded_file)
            obj.attachment = file_path
        super().save_model(request, obj, form, change)

    def attachment_link(self, obj):
        if not obj.attachment:
            return "-"
        return obj.attachment

    attachment_link.short_description = "Вложение"

from django_celery_beat.models import (
    PeriodicTask,
    IntervalSchedule,
    CrontabSchedule,
    SolarSchedule,
    ClockedSchedule,
)
admin.site.unregister(PeriodicTask)
admin.site.unregister(IntervalSchedule)
admin.site.unregister(CrontabSchedule)
admin.site.unregister(SolarSchedule)
admin.site.unregister(ClockedSchedule)
admin.site.unregister(Group)