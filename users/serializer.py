from rest_framework import serializers
from rest_framework.exceptions import APIException
from rest_framework.serializers import ModelSerializer
from datetime import datetime
from django.utils import timezone

from lms.serializer import LessonShortSerializer, SubscriptionSerializer
from lms.serializer_short import CourseShortSerializer
from .models import Payment, User
from .servises import convert_rub_to_dollars
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer


class PaymentSerializer(ModelSerializer):
    """Сериализатор платежей.

    Принимает сумму в рублях и объект оплаты (курс или урок), конвертирует
    сумму в доллары и возвращает данные платежа со статусами RUB/USD.
    """

    class Meta:
        model = Payment
        fields = "__all__"
        read_only_fields = ["status", "session_id", "link"]

    def __init__(self, *args, stripe_data=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.stripe_data = stripe_data

    def validate(self, attrs):
        course = attrs.get("paid_course")
        lesson = attrs.get("paid_lesson")
        if course and lesson:
            raise serializers.ValidationError(
                "Оплатить можно либо курс, либо урок — не оба сразу."
            )
        if not course and not lesson:
            raise serializers.ValidationError(
                "Укажите оплачиваемый курс (поле paid_course) или урок (поле paid_lesson)."
            )
        return attrs

    def create(self, validated_data):
        original_amount = validated_data["amount"]
        amount_in_dollars = convert_rub_to_dollars(original_amount)

        if amount_in_dollars is None:
            raise APIException("Сервис конвертации валют недоступен, попробуйте позже.")

        validated_data["amount"] = amount_in_dollars
        instance = super().create(validated_data)
        instance._amount_rub = original_amount
        return instance

    def to_representation(self, instance):
        amount_rub = getattr(instance, "_amount_rub", None)
        rep = super().to_representation(instance)
        rep["amount"] = {
            "RUB": round(amount_rub / 100, 2) if amount_rub is not None else None,
            "USD": round(instance.amount / 100, 2),
        }

        if self.stripe_data is not None:
            rep["stripe"] = {
                "session_id": self.stripe_data.id,
                "payment_status": self.stripe_data.payment_status,
                "amount_total": round(
                    self.stripe_data.amount_total / 100, 2
                ),  # центы → доллары
                "currency": self.stripe_data.currency,
                "created": datetime.fromtimestamp(
                    self.stripe_data.created,
                ),
            }
            line_items = (
                self.stripe_data.line_items.data if self.stripe_data.line_items else []
            )
            rep["stripe"]["items"] = [
                {
                    "name": item.description,
                    "amount": round(item.amount_total / 100, 2),
                }
                for item in line_items
            ]
        return rep


class UserShortSerializer(ModelSerializer):
    """Краткая карточка пользователя с его курсами и уроками.

    Используется в списках и вложенных представлениях, где не нужны лишние поля.
    """

    lessons = LessonShortSerializer(many=True, read_only=True)
    courses = CourseShortSerializer(many=True, read_only=True)

    class Meta:
        model = User
        # password включаем в fields, а exclude убираем совсем
        fields = ["id", "email", "city", "avatar", "lessons", "courses"]


class UserSerializer(ModelSerializer):
    """Полные данные пользователя с вычисляемым признаком модератора.
    Пароль принимается только на запись (write_only) и хешируется через create_user.
    """

    # is_moder = serializers.SerializerMethodField()
    # lessons = LessonShortSerializer(many=True, read_only=True)
    # courses = CourseShortSerializer(many=True, read_only=True)
    # subscriptions = SubscriptionSerializer(many=True, read_only=True)
    subscriptions = serializers.SerializerMethodField()

    class Meta:
        model = User
        # password включаем в fields, а exclude убираем совсем
        fields = [
            "id",
            "email",
            "password",
            "phone",
            "city",
            "avatar",
            # "is_moder",
            # "lessons",
            # "courses",
            "subscriptions",
        ]
        extra_kwargs = {"password": {"write_only": True}}

    def get_is_moder(self, obj):
        # !!!!!!!!! obj — это уже пользователь. !!!!!!!!!!
        if obj.groups.filter(name="moders").exists():
            return "Модератор"
        return None

    def create(self, validated_data):
        user = User.objects.create_user(**validated_data)
        return user

    def get_subscriptions(self, obj):
        courses = [sub.course for sub in obj.subscriptions.all()]
        return CourseShortSerializer(courses, many=True).data


class LoginSerializer(TokenObtainPairSerializer):
    def validate(self, attrs):
        data = super().validate(attrs)  # проверили логин/пароль — всё ок
        self.user.last_login = timezone.now()
        self.user.save(update_fields=["last_login"])
        return data
