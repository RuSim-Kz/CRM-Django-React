from rest_framework import  permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken
from django.contrib.auth import authenticate
from .serializers import UserSerializer
from .models import AccountAccess, User, UserTemplates
from django.shortcuts import get_object_or_404
from accounts.models import WhatsAppAccount, AvitoAccount
from messaging.models import VKIntegration


class LoginView(APIView):
    permission_classes = (permissions.AllowAny,)

    def post(self, request):
        username = request.data.get('username')
        password = request.data.get('password')

        if not username or not password:
            return Response(
                {'error': 'Пожалуйста, укажите имя пользователя и пароль'},
                status=status.HTTP_400_BAD_REQUEST
            )

        user = authenticate(username=username, password=password)

        if user:
            refresh = RefreshToken.for_user(user)
            return Response({
                'token': str(refresh.access_token),
                'user': UserSerializer(user).data
            })
        else:
            return Response(
                {'error': 'Неверные учетные данные'},
                status=status.HTTP_401_UNAUTHORIZED
            )

class VerifyTokenView(APIView):
    permission_classes = (permissions.IsAuthenticated,)

    def get(self, request):
        print(f"VerifyTokenView called by user: {request.user.username}")
        return Response({
            'user': UserSerializer(request.user).data
        })

class DistributionView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        current_user_workplace = request.user.workplace
        is_admin = request.user.is_superuser or request.user.is_staff
        if is_admin:
            avito_accounts = AvitoAccount.objects.filter(is_active=True)
            whatsapp_accounts = WhatsAppAccount.objects.filter(is_active=True)
            vk_integrations = VKIntegration.objects.all()
            distribution = AccountAccess.objects.all()
            users = User.objects.filter(is_active=True, role__in=['manager', 'senior_manager'])
        else:
            avito_accounts = AvitoAccount.objects.filter(is_active=True, workplace=current_user_workplace)
            whatsapp_accounts = WhatsAppAccount.objects.filter(is_active=True, workplace=current_user_workplace)
            vk_integrations = VKIntegration.objects.all()  # если будет связь с workplace — фильтровать
            distribution = AccountAccess.objects.filter(user__workplace=current_user_workplace)
            users = User.objects.filter(is_active=True, role__in=['manager', 'senior_manager'], workplace=current_user_workplace)
        accounts_data = []
        current_distribution = []
        for d in distribution:
            current_distribution.append({
                'user_id': d.user.id,
                'account_id': d.account_user_id,
                'account_platform': d.account_platform
            })
        for acc in avito_accounts:
            accounts_data.append({
                "user_id": acc.user_id,
                "platform": "avito",
                "name": acc.name
            })
        for acc in whatsapp_accounts:
            accounts_data.append({
                "user_id": acc.phone_number,
                "platform": "whatsapp",
                "name": acc.name
            })
        for vk in vk_integrations:
            accounts_data.append({
                "user_id": vk.group_id,
                "platform": "vk",
                "name": f"ВКонтакте: {vk.group_id}"
            })
        user_data = []
        for user in users:
            user_data.append({
                "user_id": user.id,
                "name": f"{user.lastname} {user.firstname}"
            })
        result = {
            "user_data": user_data,
            "accounts_data": accounts_data,
            "current_distribution": current_distribution,
            "workplace": current_user_workplace.name if current_user_workplace else None
        }
        return Response({"result": result}, status=status.HTTP_200_OK)

    def post(self, request):
        current_user = request.user
        current_workplace = current_user.workplace
        
        # Удаляем только распределения для текущего workplace
        AccountAccess.objects.filter(
            user__workplace=current_workplace
        ).delete()
        
        # Создаем новые записи только для текущего workplace
        new_distributions = request.data.get('distribution', [])
        for distr in new_distributions:
            for user_id, accounts in distr.items():
                try:
                    user = User.objects.get(
                        id=user_id,
                        workplace=current_workplace
                    )
                    
                    for account_info in accounts:
                        AccountAccess.objects.create(
                            user=user,
                            account_user_id=account_info.get("account_user_id"),  # account_id
                            account_platform=account_info.get("account_platform")  # platform
                        )
                except User.DoesNotExist:
                    continue
        
        return Response({'status': 'success'}, status=status.HTTP_201_CREATED)
        
class UsersView(APIView):
    permission_classes = [permissions.AllowAny]

    def get(self, request):
        users = User.objects.all()
        serializer = UserSerializer(users, many=True)
        return Response(serializer.data, status=200)

    def options(self, request, *args, **kwargs):
        return Response(status=204)

class UserTemplatesView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def replace_template_variables(self, text, user):
        """Заменяет шаблонные переменные в тексте на данные пользователя"""
        replacements = {
            '***Имя***': user.firstname,
            '***Фамилия***': user.lastname,
            '***Отчество***': user.middlename if user.middlename else '',
            '***Телефон***': user.phone_number if user.phone_number else '',
            '***Должность***': user.get_role_display() if hasattr(user, 'get_role_display') else '',
        }
        
        for pattern, replacement in replacements.items():
            text = text.replace(pattern, replacement)
        
        return text

    def get(self, request):
        data = []
        user = request.user
        templates = UserTemplates.objects.all()
        
        for template in templates:
            processed_text = self.replace_template_variables(template.text, user)
            
            data.append({
                "id": template.id,
                "name": template.name,
                "text": processed_text, 
                "original_text": template.text,  
                "attachment": template.attachment
            })
            
        return Response(data, status=status.HTTP_200_OK)

class AddUserTemplate(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        user = request.user
        name = request.data.get("name")
        text = request.data.get("text")
        if not name or not text:
            return Response({"error": "name and text are required"}, status=status.HTTP_400_BAD_REQUEST)
        UserTemplates.objects.create(user=user, name=name, text=text)
        return Response({"result": "success"}, status=status.HTTP_201_CREATED)

class DeleteUserTemplate(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        user = request.user
        template_id = request.data.get("id")
        UserTemplates.objects.filter(user=user, id=template_id).delete()
        return Response({"result": "success"}, status=status.HTTP_200_OK)

class ChangeUserTemplate(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        user = request.user
        template_id = request.data.get("id")
        name = request.data.get("name")
        text = request.data.get("text")
        try:
            template = UserTemplates.objects.get(user=user, id=template_id)
            template.name = name
            template.text = text
            template.save()
            return Response({"result": "success"}, status=status.HTTP_200_OK)
        except UserTemplates.DoesNotExist:
            return Response({"error": "Template not found"}, status=status.HTTP_404_NOT_FOUND)

class AllDistributionView(APIView):
    permission_classes = [permissions.IsAuthenticated]
    def get(self, request):
        current_distribution = AccountAccess.objects.all()
        workplaces = {}
        used_accounts = set()
        for data in current_distribution:
            user = data.user
            user_name = f'{user.lastname} {user.firstname}'
            workplace = user.workplace.name if user.workplace else 'Без точки'
            platform = data.account_platform
            account = None
            if platform == "avito":
                account = AvitoAccount.objects.filter(user_id=data.account_user_id).first()
            elif platform == "whatsapp":
                account = WhatsAppAccount.objects.filter(phone_number=data.account_user_id).first()
            elif platform == "vk":
                account = VKIntegration.objects.filter(group_id=data.account_user_id).first()
            if not account:
                continue
            used_accounts.add((platform, account.group_id if platform == 'vk' else account.name))
            if workplace not in workplaces:
                workplaces[workplace] = {}
            if user_name not in workplaces[workplace]:
                workplaces[workplace][user_name] = []
            acc_name = f"ВКонтакте: {account.group_id}" if platform == 'vk' else account.name
            workplaces[workplace][user_name].append({
                "platform": platform,
                "name": acc_name
            })
        unassigned = {"avito": [], "whatsapp": [], "vk": []}
        for acc in AvitoAccount.objects.filter(is_active=True):
            if ("avito", acc.name) not in used_accounts:
                unassigned["avito"].append({"platform": "avito", "name": acc.name})
        for acc in WhatsAppAccount.objects.filter(is_active=True):
            if ("whatsapp", acc.name) not in used_accounts:
                unassigned["whatsapp"].append({"platform": "whatsapp", "name": acc.name})
        for vk in VKIntegration.objects.all():
            if ("vk", vk.group_id) not in used_accounts:
                unassigned["vk"].append({"platform": "vk", "name": f"ВКонтакте: {vk.group_id}"})
        result = []
        for workplace, users in workplaces.items():
            users_list = []
            for user_name, accounts in users.items():
                users_list.append({
                    "user_name": user_name,
                    "accounts": accounts
                })
            result.append({
                "workplace": workplace,
                "users": users_list
            })
        unassigned_users = []
        for platform, accs in unassigned.items():
            if accs:
                unassigned_users.append({
                    "user_name": platform.capitalize(),
                    "accounts": accs
                })
        if unassigned_users:
            result.insert(0, {
                "workplace": "Без точки",
                "users": unassigned_users
            })
        return Response({"result": result}, status=status.HTTP_200_OK)

class ChangeMyRoleView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        user = request.user
        if user.role == "senior_manager":
            User.objects.filter(pk = user.pk).update(role="admin")
            return Response({'user': UserSerializer(user).data}, status=status.HTTP_200_OK)
        elif user.role == "admin":
            User.objects.filter(pk = user.pk).update(role="senior_manager")
            return Response({'user': UserSerializer(user).data}, status=status.HTTP_200_OK)
        else:
            return Response({"result": "access denied"}, status=status.HTTP_403_FORBIDDEN)
