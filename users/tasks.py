import logging

from celery import shared_task
from datetime import timedelta
from django.utils import timezone
from django.contrib.auth import get_user_model
from django.db.models import Q

User = get_user_model()

logger = logging.getLogger(__name__)


@shared_task
def deactivate_inactive_users():
    cutoff = timezone.now() - timedelta(days=30)

    users = User.objects.filter(
        Q(last_login__lt=cutoff) | Q(last_login__isnull=True), is_active=True
    )

    updated_count = users.update(is_active=False)

    logger.info(
        "'Деактичировано %d пользователей не заходивших больше 1 месяца'", updated_count
    )
