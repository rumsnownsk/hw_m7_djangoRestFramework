# lms/signals.py
from django.db.models.signals import post_save, post_delete
from django.db import transaction

from django.dispatch import receiver

from config.settings import MAIL_SEND_INTERVAL
from .tasks import send_course_update_notification
from .models import Course, Lesson


@receiver([post_save, post_delete], sender=Lesson)
def touch_course_on_lesson_change(sender, instance, **kwargs):
    instance.course.save()


@receiver(post_save, sender=Course)
def enqueue_course_update(sender, instance, created, **kwargs):
    if created:
        return
    transaction.on_commit(
        lambda: send_course_update_notification.apply_async(
            args=[instance.pk],
            countdown=MAIL_SEND_INTERVAL,
        )
    )
    # send_course_update_notification.delay_on_commit(instance.pk)
    # send_course_update_notification.apply_async(
    #     args=[instance.pk],
    #     countdown=MAIL_SEND_INTERVAL,
    # )
