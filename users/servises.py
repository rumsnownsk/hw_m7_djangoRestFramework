import time

import requests
import stripe
import logging
from datetime import datetime

from rest_framework.exceptions import APIException
from forex_python.converter import CurrencyRates, RatesNotAvailableError
from django.core.cache import cache

from config.settings import STRIPE_API_KEY

stripe.api_key = STRIPE_API_KEY

logger = logging.getLogger(__name__)

CACHE_KEY = "rub_usd_rate"


def convert_rub_to_dollars(amount):
    """Конвертирование рубля в долар."""
    cached = cache.get(CACHE_KEY)
    if cached is not None:
        rate = cached["rate"]
        logger.info(f"Курс RUB/USD взят из кэша: {cached['rate']} (сохранён {
            datetime.fromtimestamp(cached['timestamp']).strftime("%H:%M:%S %d-%m-%Y")
        })")
    else:
        try:
            c = CurrencyRates()
            rate = c.get_rate("RUB", "USD")
        except (RatesNotAvailableError, requests.exceptions.RequestException) as e:
            logger.error(f"Не удалось получить курс валют: {e}")
            return None
        cache.set(CACHE_KEY, {"rate": rate, "timestamp": time.time()})

        logger.info(f"Курс RUB/USD (получен из интернета): {rate}")
    return int(amount * rate)


def create_stripe_product(product):
    """Создаёт продукт на Страйпе."""
    try:
        return stripe.Product.create(name=product.title)
    except stripe.APIConnectionError:
        raise APIException("Не удалось соединиться с сервисом оплаты.")
    except stripe.InvalidRequestError:
        raise APIException("Страйп отклонил запрос: неверные данные продукта.")
    except stripe.AuthenticationError:
        raise APIException("Ошибка авторизации в сервисе оплаты.")
    except stripe.StripeError:
        raise APIException("Сервис оплаты временно недоступен.")


def create_stripe_price(amount, product):
    """Создаёт цену на Страйпе."""
    try:
        return stripe.Price.create(
            currency="usd", unit_amount=amount, product=product.id
        )
    except stripe.StripeError:
        raise APIException("Не удалось создать цену в сервисе оплаты.")


def create_stripe_session(price):
    """Создаёт сессию на оплату в Страйпе."""
    try:
        session = stripe.checkout.Session.create(
            success_url="http://127.0.0.1:8000/",
            line_items=[{"price": price.id, "quantity": 1}],
            mode="payment",
        )
        return session.id, session.url
    except stripe.StripeError:
        raise APIException("Не удалось создать сессию оплаты.")


def checkout_stripe_payment(session_id, expand=False):
    try:
        if expand:
            return stripe.checkout.Session.retrieve(session_id, expand=["line_items"])
        return stripe.checkout.Session.retrieve(session_id)
    except stripe.InvalidRequestError:
        raise APIException("Платёж не найден в сервисе оплаты.")
    except stripe.APIConnectionError:
        raise APIException("Не удалось соединиться с сервисом оплаты.")
    except stripe.StripeError:
        raise APIException("Сервис оплаты временно недоступен.")


# def get_stripe_client():
#     global _stripe_client
#     if _stripe_client is None:
#         if not STRIPE_API_KEY:
#             raise ValueError("STRIPE_API_KEY не задана")
#         _stripe_client = StripeClient(STRIPE_API_KEY)
#     return _stripe_client
