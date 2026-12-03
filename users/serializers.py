from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

from .models import User


class LowercaseEmailMixin:
    def to_internal_value(self, data):
        email = data.get("email") if hasattr(data, "get") else None
        if isinstance(email, str):
            data = data.copy()
            data["email"] = email.strip().lower()
        return super().to_internal_value(data)


class UserSerializer(LowercaseEmailMixin, serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ("id", "username", "email", "email_verified", "is_staff")
        read_only_fields = ("id", "email_verified", "is_staff")


class RegisterSerializer(LowercaseEmailMixin, serializers.ModelSerializer):
    password = serializers.CharField(write_only=True)

    class Meta:
        model = User
        fields = ("username", "email", "password")

    def validate(self, attrs: dict) -> dict:
        probe = User(username=attrs["username"], email=attrs["email"])
        try:
            validate_password(attrs["password"], probe)
        except DjangoValidationError as exc:
            raise serializers.ValidationError({"password": exc.messages}) from exc
        return attrs

    def create(self, validated_data: dict) -> User:
        return User.objects.create_user(**validated_data)


class VerifyEmailSerializer(serializers.Serializer):
    uid = serializers.CharField()
    token = serializers.CharField()


class PasswordResetSerializer(serializers.Serializer):
    email = serializers.EmailField()


class PasswordResetConfirmSerializer(serializers.Serializer):
    uid = serializers.CharField()
    token = serializers.CharField()
    new_password = serializers.CharField(write_only=True)
