import os
from django.core.asgi import get_asgi_application
from channels.routing import ProtocolTypeRouter, URLRouter
from channels.auth import AuthMiddlewareStack
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "messenger.settings")
django_asgi_app = get_asgi_application()
from messaging.routing import websocket_urlpatterns as messaging_ws
from accounts.routing import websocket_urlpatterns as accounts_ws
from messaging.consumers import TokenAuthMiddleware

websocket_routes = messaging_ws + accounts_ws
application = ProtocolTypeRouter({
    "http": django_asgi_app,
    "websocket": TokenAuthMiddleware(
        URLRouter(websocket_routes)
    ),
})