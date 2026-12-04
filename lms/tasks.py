# lms/tasks.py
import logging
from datetime import timedelta

from celery import shared_task
from django.core.mail import send_mail
from django.utils import timezone

from django.conf import settings

from config.log_utils import custom_logger
from config.settings import MAIL_SEND_INTERVAL, MAIL_SEND_TOLERANCE
from lms.models import Course, Subscription

# logger = custom_logger(__name__, "tasks.log")
logger = logging.getLogger(__name__)


@shared_task(
    autoretry_for=(Exception,),  # при ошибке — повторить
    retry_backoff=True,  # с нарастающей паузой
    max_retries=3,  # но не больше трёх раз
)
def send_course_update_notification(course_id):
    """Отправляет сообщение подписчикам об обновлении курса."""
    course = Course.objects.get(pk=course_id)

    # delta = "сколько прошло с нажатия «сохранить» до пробуждения задачи"
    delta = timezone.now() - course.updated_at

    #  0.5сек  < 30сек     True
    #   31сек  < 30сек     False
    # MAIL_SEND_TOLERANCE  # запас на сдвиг между записью updated_at и стартом таймера воркера
    if delta < timedelta(seconds=MAIL_SEND_INTERVAL - MAIL_SEND_TOLERANCE):
        logger.info(
            "❌ Рассылка курса '%s (id=%s)' отменена. delta='%s'",
            course.title, course.id, delta
        )
        return

    emails = (Subscription.objects.filter(course=course).values_list('user__email', flat=True))
    if not emails:
        logger.info('No subscribers to notify about course %d updates', course.pk)
        return

    send_mail(
        subject=f"Обновление курса: {course.title}",
        message=(
            f"Здравствуйте!\n\n"
            f"В курсе «{course.title}» обновились материалы.\n"
            f"Заходите и посмотрите новое!"
        ),
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=emails,
    )
    logger.info("✅ Выполнена рассылка для курса '%s'. delta='%s'", course.title, delta)
