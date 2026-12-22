from .models import Course, Lesson, Subscription, Payment
from .services import (
    create_stripe_product,
    create_stripe_price,
    create_stripe_session,
)
from drf_spectacular.utils import extend_schema, OpenApiParameter, OpenApiTypes
from rest_framework import viewsets
from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView
from rest_framework.response import Response
from django.shortcuts import get_object_or_404

from .models import Course, Lesson, Subscription
from .serializers import CourseSerializer, LessonSerializer
from .paginators import StandardResultsSetPagination
from users.permissions import IsModerator, IsNotModerator, IsOwner


class CourseViewSet(viewsets.ModelViewSet):
    queryset = Course.objects.all().order_by('id')
    serializer_class = CourseSerializer
    pagination_class = StandardResultsSetPagination

    def get_permissions(self):
        if self.action in ['create', 'destroy']:
            permission_classes = [IsAuthenticated, IsNotModerator, IsOwner]
        elif self.action in ['update', 'partial_update']:
            permission_classes = [IsAuthenticated, IsModerator | IsOwner]
        else:
            permission_classes = [IsAuthenticated]

        return [permission() for permission in permission_classes]

    def perform_create(self, serializer):
        serializer.save(owner=self.request.user)

    def get_queryset(self):
        user = self.request.user
        if user.groups.filter(name='Модераторы').exists():
            return Course.objects.all().order_by('id')
        return Course.objects.filter(owner=user).order_by('id')


class LessonViewSet(viewsets.ModelViewSet):
    queryset = Lesson.objects.all().order_by('id')
    serializer_class = LessonSerializer
    pagination_class = StandardResultsSetPagination

    def get_permissions(self):
        if self.action in ['create', 'destroy']:
            permission_classes = [IsAuthenticated, IsNotModerator, IsOwner]
        elif self.action in ['update', 'partial_update']:
            permission_classes = [IsAuthenticated, IsModerator | IsOwner]
        else:
            permission_classes = [IsAuthenticated]

        return [permission() for permission in permission_classes]

    def perform_create(self, serializer):
        serializer.save(owner=self.request.user)

    def get_queryset(self):
        user = self.request.user
        if user.groups.filter(name='Модераторы').exists():
            return Lesson.objects.all().order_by('id')
        return Lesson.objects.filter(owner=user).order_by('id')


class SubscriptionView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        summary="Подписка / отписка на курс",
        description=(
            "Если подписка на курс уже есть — удаляет её. "
            "Если подписки нет — создаёт. "
            "Возвращает сообщение о результате."
        ),
        request={
            'application/json': {
                'type': 'object',
                'properties': {
                    'course_id': {'type': 'integer', 'example': 1}
                },
                'required': ['course_id'],
            }
        },
        responses={
            200: {
                'type': 'object',
                'properties': {
                    'message': {'type': 'string', 'example': 'подписка добавлена'}
                }
            },
            401: {'description': 'Не авторизован'},
            404: {'description': 'Курс не найден'},
        },
    )
    def post(self, request, *args, **kwargs):
        user = request.user
        course_id = request.data.get('course_id')
        course = get_object_or_404(Course, id=course_id)
        subs = Subscription.objects.filter(user=user, course=course)

        if subs.exists():
            subs.delete()
            message = 'подписка удалена'
        else:
            Subscription.objects.create(user=user, course=course)
            message = 'подписка добавлена'

        return Response({"message": message})


class PaymentView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        summary="Создание платежа и ссылки на оплату",
        description=(
            "Создаёт платёж в нашей системе, продукт, цену и Checkout Session в Stripe. "
            "Возвращает ссылку на оплату и данные платежа."
        ),
        request={
            'application/json': {
                'type': 'object',
                'properties': {
                    'course_id': {'type': 'integer', 'example': 1}
                },
                'required': ['course_id'],
            }
        },
        responses={
            200: {
                'type': 'object',
                'properties': {
                    'payment_id': {'type': 'integer'},
                    'amount': {'type': 'string'},
                    'payment_link': {'type': 'string'},
                    'stripe_session_id': {'type': 'string'},
                }
            },
            401: {'description': 'Не авторизован'},
            404: {'description': 'Курс не найден'},
        },
    )
    def post(self, request, *args, **kwargs):
        user = request.user
        course_id = request.data.get('course_id')
        course = get_object_or_404(Course, id=course_id)

        # Сумма — возьмём цену курса, если есть поле price, иначе фиксированную
        amount = getattr(course, 'price', None) or 1000  # 1000 рублей по умолчанию

        # 1. Создаём запись платежа у себя (пока без ссылок)
        payment = Payment.objects.create(
            user=user,
            course=course,
            amount=amount,
        )

        # 2. Создаём продукт, цену и сессию в Stripe
        product_data = create_stripe_product(
            name=f'Курс: {course.title}',
            description=course.description or '',
        )
        price_data = create_stripe_price(
            product_id=product_data['product_id'],
            amount=amount,
        )
        session_data = create_stripe_session(
            price_id=price_data['price_id'],
            success_url='https://example.com/success',
            cancel_url='https://example.com/cancel',
        )

        # 3. Сохраняем id сессии и ссылку в наш Payment
        payment.stripe_session_id = session_data['session_id']
        payment.payment_link = session_data['payment_link']
        payment.save()

        # 4. Возвращаем данные платежа
        return Response({
            'payment_id': payment.id,
            'amount': str(payment.amount),
            'payment_link': payment.payment_link,
            'stripe_session_id': payment.stripe_session_id,
        })