from django.db import models
from django.contrib.auth.models import AbstractBaseUser, PermissionsMixin, BaseUserManager

class UserManager(BaseUserManager):
    def create_user(self, username, password=None, **extra_fields):
        if not username:
            raise ValueError("Логин обязателен")
        user = self.model(username=username, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, username, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault('role', 'admin')
        return self.create_user(username, password, **extra_fields)

class WorkPlace(models.Model):
    name = models.CharField(max_length = 255, verbose_name="Краткий адрес магазина", blank=True, null=True)
    fullname = models.CharField(max_length= 255, verbose_name="Полный адрес магазина", blank=True, null=True)

    def __str__(self):
        return self.name
    
    class Meta:
        verbose_name = "Адрес магазина"
        verbose_name_plural = "Адреса магазинов"
        
class User(AbstractBaseUser, PermissionsMixin):
    ROLE_CHOICES = [
        ("admin", "Администратор"),
        ("manager", "Менеджер"),
        ("senior_manager", "Старший менеджер")
    ]

    username = models.CharField(max_length=150, unique=True, verbose_name="Логин")
    phone_number = models.CharField(max_length=20, verbose_name="Номер телефона",null=True, blank=True)
    lastname = models.CharField(max_length=255, verbose_name="Фамилия", null=False, blank=False)
    firstname = models.CharField(max_length=255, verbose_name="Имя", null=False, blank=False)
    middlename = models.CharField(max_length=255, verbose_name="Отчество", null=True, blank=True)
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default="manager", verbose_name="Должность")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name= "Дата создания")
    is_active = models.BooleanField(default=True, verbose_name= "Активен")
    is_staff = models.BooleanField(default=False, verbose_name="Есть доступ в админку")
    is_superuser = models.BooleanField(default=False, verbose_name= "Суперпользователь")
    workplace = models.ForeignKey(WorkPlace, on_delete=models.SET_NULL, verbose_name="Место работы", blank=True, null=True)
    objects = UserManager()

    USERNAME_FIELD = 'username'
    REQUIRED_FIELDS = ['lastname', 'firstname']

    class Meta:
        verbose_name = "Пользователь"
        verbose_name_plural = "Пользователи"

    def __str__(self):
        return f"{self.lastname} {self.firstname}"

class AccountAccess(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, verbose_name="Пользователь")
    account_user_id = models.CharField(max_length=255, blank=True, null=True, verbose_name="id аккаунта")
    account_platform = models.CharField(max_length=255, blank=True, null=True, verbose_name="Платформа")

    def __str__(self):
        return f'Аккаунт {self.account_user_id}, платформа {self.account_platform}' 

class UserTemplates(models.Model):
    name = models.CharField(max_length=255, null=True, blank=True, verbose_name="Название шаблона")
    text = models.TextField(null=True, blank=True, verbose_name="Текст шаблона")
    attachment = models.TextField(null=True, blank=True, verbose_name="Вложение")
    def __str__(self):
        return self.name    
    
    class Meta:
        verbose_name = "Пользовательский шаблон"
        verbose_name_plural = "Пользовательские шаблоны"