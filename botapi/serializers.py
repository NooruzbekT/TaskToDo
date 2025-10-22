from rest_framework import serializers

class LinkByCodeSerializer(serializers.Serializer):
    code = serializers.CharField(min_length=4, max_length=8)
    telegram_user_id = serializers.IntegerField()
    telegram_chat_id = serializers.IntegerField()
    username = serializers.CharField(required=False, allow_blank=True)

class ChatSerializer(serializers.Serializer):
    telegram_chat_id = serializers.IntegerField()
