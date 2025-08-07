from .views import (avito_webhook, chat_messages, SendMessageView, FrontendAppView, AvitoWebhookView, MessageAPIView, WhatsAppAccountsView,
                    read_messages, PinChatView, UnpinChatView, EditMessageView, UnreadChatView, vk_callback, vk_send_message, vk_upload_photo, vk_upload_audio, vk_standalone_receive, clear_vk_chat, read_vk_messages,
                    VKIntegrationAPIView, VKIntegrationDetailAPIView, VKIntegrationTestAPIView, VKIntegrationStartBotAPIView, MarkChatVerifiedReadView, mark_chat_no_reply, ChatListAPIView, AvitoAccountsView, VKIntegrationsView)
from django.urls import path

urlpatterns = [
    path('vk_chats/<str:chat_id>/<str:group_id>/clear/', clear_vk_chat, name='clear_vk_chat'),
    path('chats/<str:chat_id>/<str:group_id>/vk/mark_read/', read_vk_messages),
    path('send_message/', SendMessageView.as_view(), name='send_message_root'),
    path('chats/send_message/', SendMessageView.as_view(), name='send_message'),
    path("avito/webhook/", avito_webhook, name="avito_webhook"),
    path("chats/<str:chat_id>/<str:user_id>/<str:platform>/messages/",
         chat_messages, name="chat_messages"),
    path('chats/<str:chat_id>/<str:user_id>/<str:platform>/mark_read/', read_messages),
    path('chats/<str:chat_id>/<str:user_id>/<str:platform>/pin_chat/', PinChatView.as_view(), name = "pin_chat"),
    path('chats/<str:chat_id>/<str:user_id>/<str:platform>/unpin_chat/', UnpinChatView.as_view(), name = "unpin_chat"),
    path('chats/<str:chat_id>/<str:user_id>/<str:platform>/<str:message_id>/edit_message/', EditMessageView.as_view(), name = "edit_message"),
    path('chats/<str:chat_id>/<str:user_id>/<str:platform>/mark_unread/', UnreadChatView.as_view(), name = "unread_chat"),
    path("",FrontendAppView.as_view(), name="frontend-root"),
    path('webhook/', AvitoWebhookView.as_view(), name='avito-webhook'),
    path('messages/', MessageAPIView.as_view(), name='messages'),
    path('whatsapp/accounts/', WhatsAppAccountsView.as_view(), name='whatsapp-accounts'),
    path('vk/callback/', vk_callback, name='vk_callback'),
    path('vk/send_message/', vk_send_message, name='vk_send_message'),
    path('vk/upload_photo/', vk_upload_photo, name='vk_upload_photo'),
    path('vk/upload_audio/', vk_upload_audio, name='vk_upload_audio'),
    path('vk/standalone/', vk_standalone_receive, name='vk_standalone_receive'),
    path('chats/<str:chat_id>/<str:user_id>/<str:platform>/', chat_messages, name='chat_messages_compat'),
    
    # Новые API для управления VK интеграциями
    path('vk/integrations/', VKIntegrationAPIView.as_view(), name='vk_integrations'),
    path('vk/integrations/<int:integration_id>/', VKIntegrationDetailAPIView.as_view(), name='vk_integration_detail'),
    path('vk/integrations/<int:integration_id>/test/', VKIntegrationTestAPIView.as_view(), name='vk_integration_test'),
    path('vk/integrations/<int:integration_id>/start_bot/', VKIntegrationStartBotAPIView.as_view(), name='vk_integration_start_bot'),
    path('chats/<str:chat_id>/<str:group_id>/vk/pin_chat/', PinChatView.as_view(), {'platform': 'vk'}, name = "pin_vk_chat"),
    path('chats/<str:chat_id>/<str:group_id>/vk/unpin_chat/', UnpinChatView.as_view(), {'platform': 'vk'}, name = "unpin_vk_chat"),
    path('chats/<str:chat_id>/<str:user_id>/<str:platform>/mark_verified_read/', MarkChatVerifiedReadView.as_view()),
    path('chats/<str:chat_id>/<str:group_id>/vk/mark_verified_read/', MarkChatVerifiedReadView.as_view()),
    path('chats/<str:chat_id>/<str:user_id>/<str:platform>/no_reply/', mark_chat_no_reply, name='mark_chat_no_reply'),
    path('chats/<str:chat_id>/<str:group_id>/vk/no_reply/', mark_chat_no_reply, {'platform': 'vk'}, name='mark_vk_chat_no_reply'),
    path('chats/', ChatListAPIView.as_view(), name='chat-list-api'),
]

urlpatterns += [
    path('avito_accounts/', AvitoAccountsView.as_view()),
    path('vk_integrations/', VKIntegrationsView.as_view()),
]