# from demoapp.models import Widget
from datetime import timedelta

from celery import shared_task
from django.core.mail import send_mail
from django.utils import timezone

from django.conf import settings

from config.settings import CELERY_UPDATE_DELAY
from lms.models import Course, Subscription


@shared_task
def send_course_update_notification(course_id):
    """ Отправляет сообщение подписчикам об обновлении курса. """
    course = Course.objects.get(pk=course_id)

    delta = timezone.now() - course.updated_at
    # print(f">>> delta: {delta}")
    # print(f">>> timedelta(seconds=CELERY_UPDATE_DELAY - 2): {timedelta(seconds=CELERY_UPDATE_DELAY - 2)}")

    if delta < timedelta(seconds=CELERY_UPDATE_DELAY - 2):
        return

    emails = [sub.user.email for sub in Subscription.objects.filter(course=course)]
    if emails:
        send_mail(
            subject=f"Обновление курса: {course.title}",
            message=(
                f'Здравствуйте!\n\n'
                f'В курсе «{course.title}» обновились материалы.\n'
                f'Заходите и посмотрите новое!'
            ),
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=emails,
        )