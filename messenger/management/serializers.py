from rest_framework import serializers
from .models import User  

class UserSerializer(serializers.ModelSerializer):
    workplace_name = serializers.CharField(source='workplace.name', read_only=True)
    
    class Meta:
        model = User
        fields = [
            'id', 'username',
            'firstname', 'lastname', 'middlename',
            'phone_number', 'role', 'created_at', 'is_active', 'is_staff', 'is_superuser',
            'workplace', 'workplace_name'
        ]  