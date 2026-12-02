from django.utils import timezone
from drf_yasg import openapi
from drf_yasg.utils import swagger_auto_schema

from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import generics
from rest_framework.filters import OrderingFilter, SearchFilter
from rest_framework.generics import (
    CreateAPIView,
    ListAPIView,
    RetrieveAPIView,
    get_object_or_404,
)
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.views import APIView

from users.models import Payment, User
from users.permissions import IsCurrentUser
from users.serializer import (
    PaymentSerializer,
    UserSerializer,
    UserShortSerializer,
    LoginSerializer,
)
from users.servises import (
    create_stripe_price,
    create_stripe_session,
    create_stripe_product,
    checkout_stripe_payment,
)
from rest_framework.response import Response
from rest_framework_simplejwt.views import TokenObtainPairView


class UserCreateAPIView(CreateAPIView):
    """Регистрация нового пользователя."""

    serializer_class = UserSerializer
    queryset = User.objects.all()

    @swagger_auto_schema(
        operation_summary="Регистрация",
        operation_description="""
    Создаёт пользователя и хеширует пароль. Авторизация не требуется.

    Тело запроса:

    - `email` *(обязательно)* — адрес почты, он же логин;
    - `password` *(обязательно)* — пароль (в ответе не возвращается);
    - `phone` — телефон;
    - `city` — город;
    - `avatar` — ссылка на аватар.
            """,
        responses={
            201: openapi.Response("Пользователь создан", UserSerializer),
            400: openapi.Response(
                "Ошибка валидации",
                examples={
                    "application/json": {
                        "email": ["Уже существует пользователь с такой почтой."]
                    }
                },
            ),
        },
        tags=["Пользователи"],
    )
    def post(self, request, *args, **kwargs):
        return super().post(request, *args, **kwargs)


class UserListAPIView(ListAPIView):
    serializer_class = UserSerializer
    # queryset = User.objects.all()
    queryset = User.objects.all().prefetch_related("subscriptions__course__owner")

    @swagger_auto_schema(
        operation_summary="Список пользователей",
        operation_description="""
    Возвращает всех зарегистрированных пользователей.
    В каждом объекте видно его курсы и уроки (краткие карточки).
            """,
        responses={
            200: openapi.Response("Список пользователей", UserSerializer(many=True)),
            401: openapi.Response("Требуется авторизация"),
        },
        tags=["Пользователи"],
    )
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)


class UserCurrentAPIView(RetrieveAPIView):
    """Профиль текущего пользователя (по токену, без pk в URL)."""

    serializer_class = UserSerializer
    permission_classes = [IsAuthenticated]
    queryset = User.objects.all()

    @swagger_auto_schema(
        operation_summary="Мой профиль",
        operation_description="""
    Возвращает профиль того, кто авторизован по токену.
    ID в URL не нужен — пользователь определяется по JWT.

    В ответе: полные данные, курсы, уроки и признак модератора
    (`is_moder` = «Модератор» или null).
            """,
        responses={
            200: openapi.Response("Профиль текущего пользователя", UserSerializer),
            401: openapi.Response("Требуется авторизация"),
        },
        tags=["Пользователи"],
    )
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)

    def get_object(self):
        # Мы сами говорим: «объект — это request.user»
        return self.request.user


class UserRetrieveUpdateDestroyAPIView(generics.RetrieveUpdateDestroyAPIView):
    """Профиль пользователя: просмотр, изменение, удаление.

    Полные данные видит только сам пользователь, чужие — краткие.
    Изменение и удаление доступны только владельцу.
    """

    serializer_class = UserSerializer
    queryset = User.objects.all()

    def get_permissions(self):
        if self.request.method in ("PUT", "PATCH", "DELETE"):
            self.permission_classes = (IsAuthenticated, IsCurrentUser)
        else:
            self.permission_classes = (IsAuthenticated,)

        return [permission() for permission in self.permission_classes]

    def get_serializer_class(self):
        pk = self.kwargs.get(self.lookup_field)  # pk из URL, строка
        user = self.request.user
        if pk and user.is_authenticated and int(pk) == user.pk:
            return UserSerializer  # свой профиль — полный вид
        return UserShortSerializer  # чужой — укороченный

    @swagger_auto_schema(
        operation_summary="Просмотр профиля",
        operation_description="""
Свой профиль — полные данные, чужой — краткие (id, email, курсы, уроки).
        """,
        responses={
            200: openapi.Response("Данные пользователя", UserShortSerializer),
            401: openapi.Response("Требуется авторизация"),
            404: openapi.Response("Пользователь не найден"),
        },
        tags=["Пользователи"],
    )
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)

    @swagger_auto_schema(
        tags=["Пользователи"],
        operation_summary="Изменить профиль (полностью)",
        operation_description="""
Полная замена данных: не переданные поля обнулятся.
Доступно только владельцу профиля.

Тело запроса — те же поля, что и при регистрации (`email`, `password`,
`phone`, `city`, `avatar`).
        """,
    )
    def put(self, request, *args, **kwargs):
        return super().put(request, *args, **kwargs)

    @swagger_auto_schema(
        operation_summary="Изменить профиль (частично)",
        operation_description="""
    Обновляет только переданные поля — остальные не трогает.
    Доступно только владельцу профиля.
            """,
        responses={
            200: openapi.Response("Профиль обновлён", UserSerializer),
            400: openapi.Response("Ошибка валидации"),
            401: openapi.Response("Требуется авторизация"),
            403: openapi.Response("Изменять можно только свой профиль"),
            404: openapi.Response("Пользователь не найден"),
        },
        tags=["Пользователи"],
    )
    def patch(self, request, *args, **kwargs):
        return super().patch(request, *args, **kwargs)

    @swagger_auto_schema(
        operation_summary="Удалить профиль",
        operation_description="Удаляет пользователя безвозвратно. Доступно только владельцу.",
        responses={
            204: openapi.Response("Профиль удалён"),
            401: openapi.Response("Требуется авторизация"),
            403: openapi.Response("Удалять можно только свой профиль"),
            404: openapi.Response("Пользователь не найден"),
        },
        tags=["Пользователи"],
    )
    def delete(self, request, *args, **kwargs):
        return super().delete(request, *args, **kwargs)


# Create your views here.
class PaymentListAPIView(generics.ListAPIView):
    """Список платежей пользователя.

    Поддерживает фильтрацию по курсу и уроку, сортировку по дате и поиск.
    """

    queryset = Payment.objects.all()
    serializer_class = PaymentSerializer

    filter_backends = [DjangoFilterBackend, OrderingFilter, SearchFilter]

    filterset_fields = ("paid_lesson", "paid_course")
    ordering_fields = ("payment_date",)

    @swagger_auto_schema(
        operation_summary="Список платежей",
        operation_description="Фильтры передаются в query-параметрах; сортировка — через ordering.",
        responses={
            200: openapi.Response("Список платежей", PaymentSerializer(many=True)),
            401: openapi.Response("Требуется авторизация"),
        },
        tags=["Платежи"],
    )
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)


class PaymentCreateAPIView(CreateAPIView):
    """Создание платежа.

    Конвертирует сумму из рублей в доллары, регистрирует продукт
    и цену в Stripe и возвращает ссылку на страницу оплаты.
    """

    @swagger_auto_schema(
        operation_summary="Создать платёж",
        operation_description=(
            "Принимает сумму в рублях и объект оплаты (курс или урок). "
            "Возвращает платёж со статусом `pending` и ссылкой на оплату в Stripe."
        ),
        responses={
            201: openapi.Response("Платёж создан", PaymentSerializer),
            400: openapi.Response(
                "Ошибка валидации",
                examples={
                    "application/json": {
                        "non_field_errors": [
                            "Оплатить можно либо курс, либо урок — не оба сразу."
                        ]
                    }
                },
            ),
            500: openapi.Response(
                "Сервис оплаты недоступен",
                examples={
                    "application/json": {"detail": "Не удалось создать сессию оплаты."}
                },
            ),
        },
        tags=["Платежи"],
    )
    def post(self, request, *args, **kwargs):
        return super().post(request, *args, **kwargs)

    serializer_class = PaymentSerializer
    queryset = Payment.objects.all()

    def perform_create(self, serializer):
        payment = serializer.save(user=self.request.user)

        product = create_stripe_product(payment.get_paid_object())
        payment.stripe_product_id = product.id

        price = create_stripe_price(payment.amount, product)
        payment.stripe_price_id = price.id

        session_id, payment_link = create_stripe_session(price)

        payment.session_id = session_id
        payment.link = payment_link
        payment.save()


class PaymentAPIView(APIView):
    """Статус платежа.

    Запрашивает актуальное состояние сессии в Stripe и синхронизирует
    его с базой данных. Используется для проверки, оплачен ли платёж.
    """

    @swagger_auto_schema(
        operation_summary="Проверить статус платежа",
        operation_description="""
    Запрашивает статус сессии в Stripe и синхронизирует его с базой:
    `paid` при успешной оплате, `canceled` при истечении сессии.
    Доступен только владельцу платежа.
            """,
        responses={
            200: openapi.Response("Текущий статус платежа", PaymentSerializer),
            404: openapi.Response(
                "Платёж не найден или принадлежит другому пользователю"
            ),
            500: openapi.Response("Сервис оплаты недоступен"),
        },
        tags=["Платежи"],
    )
    def get(self, request, pk):
        payment = get_object_or_404(Payment, pk=pk, user=request.user)

        info = checkout_stripe_payment(payment.session_id, expand=True)

        if info.payment_status == "paid" and payment.status != "paid":
            payment.status = "paid"
            payment.payment_date = timezone.now()
            payment.save()
        if info.payment_status == "expired" and payment.status == "pending":
            payment.status = "canceled"
            payment.save()

        serializer = PaymentSerializer(payment, stripe_data=info)
        return Response(serializer.data)


class LoginView(TokenObtainPairView):
    serializer_class = LoginSerializer
