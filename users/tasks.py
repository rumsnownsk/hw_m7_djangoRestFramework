from celery import shared_task
from datetime import timedelta
from django.utils import timezone
from django.contrib.auth import get_user_model
from django.db.models import Q

User = get_user_model()

@shared_task
def deactivate_inactive_users():
    cutoff = timezone.now() - timedelta(days=30)

    users = User.objects.filter(
        Q(last_login__lt=cutoff) | Q(last_login__isnull=True)
    )
    print("Найдено:", users.count())
    updated = users.update(is_active=False)
    print("Обновлено строк:", updated)


