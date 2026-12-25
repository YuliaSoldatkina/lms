import stripe
from django.conf import settings

stripe.api_key = settings.STRIPE_SECRET_KEY


def create_stripe_product(name, description=''):
    """
    Создаёт продукт в Stripe.
    Возвращает словарь с id продукта.
    """
    product = stripe.Product.create(
        name=name,
        description=description or None,
    )
    return {'product_id': product['id']}


def create_stripe_price(product_id, amount):
    """
    Создаёт цену для продукта в Stripe.
    amount — сумма в рублях (или другой валюте), передаём в копейках.
    Возвращает словарь с id цены.
    """
    price = stripe.Price.create(
        product=product_id,
        unit_amount=int(amount * 100),  # в копейках
        currency='rub',
    )
    return {'price_id': price['id']}


def create_stripe_session(price_id, success_url, cancel_url):
    """
    Создаёт Checkout Session для оплаты.
    Возвращает словарь с id сессии и ссылкой на оплату.
    """
    session = stripe.checkout.Session.create(
        line_items=[{'price': price_id, 'quantity': 1}],
        mode='payment',
        success_url=success_url,
        cancel_url=cancel_url,
    )
    return {
        'session_id': session['id'],
        'payment_link': session['url'],
    }


def retrieve_stripe_session(session_id):
    """
    Получает данные о сессии по её id.
    Возвращает словарь со статусом и id сессии.
    """
    session = stripe.checkout.Session.retrieve(session_id)
    return {
        'session_id': session['id'],
        'payment_status': session.get('payment_status'),
        'status': session.get('status'),
    }