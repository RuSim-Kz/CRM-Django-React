from django.urls import path
from .views import LoginView, VerifyTokenView, DistributionView, UsersView, UserTemplatesView, AddUserTemplate, DeleteUserTemplate, ChangeUserTemplate, AllDistributionView, ChangeMyRoleView
from django.http import HttpResponse

def root(request):
    return HttpResponse('CRM backend is running.')

urlpatterns = [
    path('', root),
    path('auth/login/', LoginView.as_view(), name='login'),
    path('auth/verify/', VerifyTokenView.as_view(), name='verify'),
    path('auth/users/', UsersView.as_view(), name='users_slash'),
    path('auth/users', UsersView.as_view(), name='users_noslash'),
    path('management/distribute_users/', DistributionView.as_view(), name='distribute_users'),
    path('management/destribution/', DistributionView.as_view(), name='distribution'),
    path('management/templates/', UserTemplatesView.as_view(), name = "user_templates"),
    path('management/add_template/', AddUserTemplate.as_view(), name = "add_user_template"),
    path('management/delete_template/', DeleteUserTemplate.as_view(), name = "delete_user_template"),
    path('management/change_template/', ChangeUserTemplate.as_view(), name = "change_user_template"),
    path('management/all_distribution/', AllDistributionView.as_view(), name = "all_distribution"),
    path("management/change_my_role/", ChangeMyRoleView.as_view(), name="change_role"),
] 