# lms/signals.py
from django.db.models.signals import post_save, post_delete
from django.dispatch import receiver
from .tasks import send_course_update_notification
from config.settings import CELERY_UPDATE_DELAY
from .models import Course, Lesson


@receiver([post_save, post_delete], sender=Lesson)
def touch_course_on_lesson_change(sender, instance, **kwargs):
    instance.course.save()
    # print(f">>>>>> {instance.course.updated_at}")


@receiver(post_save, sender=Course)
def enqueue_course_update(sender, instance, created, **kwargs):
    if created:
        return
    send_course_update_notification.apply_async(
        args=[instance.pk],
        countdown=CELERY_UPDATE_DELAY,
    )
