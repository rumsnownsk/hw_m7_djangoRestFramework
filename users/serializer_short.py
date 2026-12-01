from rest_framework.serializers import ModelSerializer

from .models import User


class UserIdNameSerializer(ModelSerializer):
    class Meta:
        model = User
        fields = ('id', 'first_name', 'email')
