# from demoapp.models import Widget

from celery import shared_task


@shared_task
def print_hell():
    print("Heellll")

