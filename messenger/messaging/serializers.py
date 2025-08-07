from rest_framework import serializers
from .models import Message, Chat
from management.models import User  

class SenderSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ("firstname", "lastname")

class SimpleMessageSerializer(serializers.ModelSerializer):
    class Meta:
        model = Message
        fields = [
            'message_id',
            'from_me',
            'text_content'
        ]

class MessageSerializer(serializers.ModelSerializer):
    sender = SenderSerializer(read_only=True)
    replied_message = SimpleMessageSerializer(read_only=True)
    
    class Meta:
        model = Message
        fields = "__all__"

class ChatSerializer(serializers.ModelSerializer):
    class Meta:
        model = Chat
        fields = [
            'id',
            'chat_id',
            'user_id',
            'platform',
            'name',
            'user_url',
            'ad_text',
            'ad_price',
            'ad_url',
            'photo_url'
        ]