from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError
from rest_framework import serializers
from rest_framework.exceptions import ValidationError

from .models import FaceSample, RecognitionRecord

# 获取用户模型（兼容自定义用户模型）
User = get_user_model()


class UserSerializer(serializers.ModelSerializer):
    """
    用户信息增删改查用的基础序列化器（不暴露密码）。
    适配管理员/普通用户权限：普通用户仅能查看自己，管理员可看全部
    """

    class Meta:
        model = User
        fields = ("id", "username", "email", "is_staff", "is_active", "date_joined")
        read_only_fields = ("id", "is_staff", "is_active", "date_joined")

    def update(self, instance, validated_data):
        """扩展：支持密码更新（仅管理员/本人可操作）"""
        if "password" in validated_data:
            password = validated_data.pop("password")
            # 密码强度校验
            try:
                validate_password(password, user=instance)
            except DjangoValidationError as e:
                raise ValidationError({"password": e.messages})
            instance.set_password(password)
        return super().update(instance, validated_data)


class UserRegisterSerializer(serializers.ModelSerializer):
    """用户注册序列化器（密码加密+唯一性校验）"""
    password = serializers.CharField(write_only=True, required=True, min_length=8)
    password_confirm = serializers.CharField(write_only=True, required=True, min_length=8)  # 新增：密码确认

    class Meta:
        model = User
        fields = ("id", "username", "password", "password_confirm", "email")
        extra_kwargs = {
            "email": {"required": False, "allow_blank": True},
            "username": {"required": True}
        }
        read_only_fields = ("id",)

    def validate(self, attrs):
        """全局校验：密码和确认密码一致"""
        if attrs["password"] != attrs["password_confirm"]:
            raise ValidationError({"password_confirm": "两次输入的密码不一致"})
        return attrs

    def validate_password(self, value: str) -> str:
        """密码强度校验（复用Django内置规则）"""
        try:
            # 注册时无user实例，直接传None
            validate_password(value, user=None)
        except DjangoValidationError as e:
            raise ValidationError(e.messages if hasattr(e, "messages") else [str(e)])
        return value

    def validate_username(self, value: str) -> str:
        """提前校验用户名唯一性（更友好）"""
        if User.objects.filter(username=value).exists():
            raise ValidationError("该用户名已被注册。")
        return value

    def create(self, validated_data):
        """创建用户并加密密码"""
        # 移除确认密码字段
        validated_data.pop("password_confirm")
        password = validated_data.pop("password")
        user = User(**validated_data)
        user.set_password(password)
        # 默认激活用户
        user.is_active = True
        try:
            user.save()
        except IntegrityError:
            raise ValidationError({"username": ["该用户名已被注册。"]})
        return user


class FaceSampleSerializer(serializers.ModelSerializer):
    """人脸样本查询/列表序列化器（返回完整信息）"""
    username = serializers.SerializerMethodField()  # 补充：显示用户名（方便前端）
    image_url = serializers.SerializerMethodField()  # 新增：返回图片完整URL

    class Meta:
        model = FaceSample
        fields = ("id", "user", "username", "image", "image_url", "embedding", "created_at")
        read_only_fields = ("id", "user", "embedding", "created_at")

    def get_username(self, obj):
        """返回关联用户的用户名"""
        return obj.user.username if obj.user else None

    def get_image_url(self, obj):
        """返回图片完整访问URL（前端直接显示）"""
        if obj.image and hasattr(obj.image, 'url'):
            request = self.context.get('request')
            if request:
                return request.build_absolute_uri(obj.image.url)
            return obj.image.url
        return ""


class FaceSampleCreateSerializer(serializers.ModelSerializer):
    """人脸样本创建序列化器（仅需上传图片，补充embedding字段支持）"""
    class Meta:
        model = FaceSample
        fields = ("id", "image", "embedding")
        read_only_fields = ("id",)  # 明确ID只读

    def create(self, validated_data):
        """创建时自动关联当前登录用户 + 支持保存embedding"""
        # 校验：确保request和user存在
        request = self.context.get("request")
        if not request or not request.user.is_authenticated:
            raise ValidationError({"detail": "请先登录后再上传人脸样本。"})

        user = request.user
        sample = FaceSample.objects.create(user=user, **validated_data)
        return sample


class RecognitionRecordSerializer(serializers.ModelSerializer):
    """人脸识别记录序列化器（补充用户名显示 + 图片URL）"""
    username = serializers.SerializerMethodField()
    image_url = serializers.SerializerMethodField()  # 新增：返回识别图片完整URL

    class Meta:
        model = RecognitionRecord
        fields = (
            "id",
            "user",
            "username",
            "image",
            "image_url",
            "recognized",
            "confidence",
            "remark",
            "created_at",
        )
        read_only_fields = ("id", "created_at")  # 明确只读字段

    def get_username(self, obj):
        """返回识别到的用户名（无则返回空）"""
        return obj.user.username if obj.user and obj.recognized else None

    def get_image_url(self, obj):
        """返回识别图片完整URL"""
        if obj.image and hasattr(obj.image, 'url'):
            request = self.context.get('request')
            if request:
                return request.build_absolute_uri(obj.image.url)
            return obj.image.url
        return ""


class FaceRecognitionRequestSerializer(serializers.Serializer):
    """人脸识别请求序列化器（仅校验图片）"""
    image = serializers.ImageField(
        required=True,
        error_messages={
            "required": "请上传人脸图片",
            "invalid_image": "请上传有效的图片文件（支持jpg/png/bmp）"
        }
    )

    def validate_image(self, value):
        """扩展：校验图片大小（比如不超过5MB）"""
        max_size = 5 * 1024 * 1024  # 5MB
        if value.size > max_size:
            raise ValidationError("上传的图片大小不能超过5MB。")
        # 补充：校验图片格式
        allowed_formats = ['JPEG', 'PNG', 'BMP', 'JPG']
        if value.content_type.split('/')[-1].upper() not in allowed_formats:
            raise ValidationError(f"仅支持{','.join(allowed_formats)}格式的图片")
        return value