from django.contrib.auth.models import User
from rest_framework import serializers
from .models import UserProfile

class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, min_length=8)
    full_name = serializers.CharField(write_only=True, required=False, allow_blank=True)
    class Meta:
        model = User
        fields = ["username", "email", "password", "full_name"]
    def create(self, data):
        full_name = data.pop("full_name", "")
        user = User.objects.create_user(**data)
        user.profile.full_name = full_name
        user.profile.save()
        return user

class ProfileSerializer(serializers.ModelSerializer):
    username = serializers.CharField(source="user.username", read_only=True)
    email = serializers.EmailField(source="user.email", required=False)
    class Meta:
        model = UserProfile
        fields = ["username", "email", "full_name", "age", "state", "district", "occupation", "education",
                  "annual_income", "category", "gender", "language", "updated_at"]
        read_only_fields = ["updated_at"]
    def update(self, instance, validated_data):
        user_data = validated_data.pop("user", {})
        if "email" in user_data:
            instance.user.email = user_data["email"]
            instance.user.save(update_fields=["email"])
        return super().update(instance, validated_data)

