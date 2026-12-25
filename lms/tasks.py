from celery import shared_task
from django.core.mail import send_mail
from django.conf import settings
from django.utils import timezone

from .models import Subscription, Course


@shared_task
def send_course_update_email(course_id):
    """
    Отправляет письмо подписчикам курса об обновлении материалов.
    """
    try:
        course = Course.objects.get(id=course_id)
    except Course.DoesNotExist:
        return f'Курс с id={course_id} не найден'


    subscribers = Subscription.objects.filter(course=course).select_related('user')
    if not subscribers.exists():
        return 'Нет подписчиков'

    emails = [sub.user.email for sub in subscribers if sub.user.email]
    if not emails:
        return 'У подписчиков нет email'

    subject = f'Обновление курса: {course.title}'
    message = (
        f'Здравствуйте!\n\n'
        f'Курс «{course.title}» был обновлён. '
        f'Загляните в материалы, чтобы не пропустить новое.\n\n'
        f'С уважением,\nКоманда LMS'
    )

    send_mail(
        subject=subject,
        message=message,
        from_email=settings.DEFAULT_FROM_EMAIL if hasattr(settings, 'DEFAULT_FROM_EMAIL') else 'noreply@lms.local',
        recipient_list=emails,
        fail_silently=False,
    )

    return f'Письма отправлены {len(emails)} подписчикам курса {course.title}'


from datetime import timedelta
from django.contrib.auth.models import User


@shared_task
def deactivate_inactive_users():
    """
    Блокирует пользователей, которые не заходили более месяца.
    Обновление происходит батчем (одним запросом).
    """
    threshold = timezone.now() - timedelta(days=30)
    updated_count = User.objects.filter(
        last_login__lt=threshold,
        is_active=True
    ).update(is_active=False)

    return f'Заблокировано пользователей: {updated_count}'