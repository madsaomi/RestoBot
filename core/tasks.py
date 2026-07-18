import logging
import httpx
from celery import shared_task

logger = logging.getLogger(__name__)


def send_telegram_message(bot_token: str, chat_id: str, text: str):
    if not bot_token or not chat_id:
        return
    url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
    try:
        httpx.post(url, json={"chat_id": chat_id, "text": text, "parse_mode": "HTML"}, timeout=5.0)
    except Exception as e:
        logger.error("Failed to send Telegram notification: %s", e)


@shared_task
def notify_new_order(order_id: int):
    from .models import Order
    try:
        order = Order.objects.select_related("restaurant", "customer").get(id=order_id)
        if order.restaurant.manager_chat_id:
            text = (
                f"🚨 <b>Новый заказ #{order.id}!</b>\n"
                f"👤 Клиент: {order.customer.full_name or order.customer.phone or order.customer.telegram_id}\n"
                f"💰 Сумма: {order.total_price} {order.restaurant.currency}\n"
                f"🚚 Тип: {order.get_order_type_display()}\n"
            )
            if order.delivery_address:
                text += f"📍 Адрес: {order.delivery_address}\n"
            if order.comment:
                text += f"📝 Комментарий: {order.comment}\n"
            send_telegram_message(order.restaurant.telegram_bot_token, order.restaurant.manager_chat_id, text)
    except Exception as e:
        logger.exception("Error in notify_new_order task")


@shared_task
def notify_order_status_change(order_id: int, new_status: str):
    from .models import Order
    try:
        order = Order.objects.select_related("restaurant", "customer").get(id=order_id)
        # Notify customer
        text = f"Ваш заказ #{order.id} изменил статус на: <b>{order.get_status_display()}</b>"
        send_telegram_message(order.restaurant.telegram_bot_token, str(order.customer.telegram_id), text)
    except Exception as e:
        logger.exception("Error in notify_order_status_change task")


@shared_task
def notify_booking_status_change(booking_id: int, new_status: str):
    from .models import Booking
    try:
        booking = Booking.objects.select_related("restaurant", "customer").get(id=booking_id)
        # Notify customer
        text = f"Ваша бронь #{booking.id} (на {booking.guests} чел.) изменила статус на: <b>{booking.get_status_display()}</b>"
        send_telegram_message(booking.restaurant.telegram_bot_token, str(booking.customer.telegram_id), text)
    except Exception as e:
        logger.exception("Error in notify_booking_status_change task")
