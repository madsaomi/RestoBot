"""
Restaurant/cafe order-and-booking bot — the reusable template.

Per-client customization lives ONLY in .env (BOT_TOKEN, RESTAURANT_ID, API_BASE_URL)
and in the Restaurant/MenuItem rows in the database. This file itself should not
need to change between clients.
"""
import asyncio
import logging
import os

from aiogram import Bot, Dispatcher, Router, F
from aiogram.filters import CommandStart, Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import (
    Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton,
    InputMediaPhoto, URLInputFile, BufferedInputFile
)
import httpx
from dotenv import load_dotenv

import api_client

load_dotenv()

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)
router = Router()

BOT_TOKEN = os.getenv("BOT_TOKEN")
WEB_APP_URL = os.getenv("WEB_APP_URL", "http://localhost:8000/")

# Delimiter for callback data — avoids breaking on ":" inside item names
CD = "|"

# ---- i18n strings (ru / uz) ----

STRINGS = {
    "ru": {
        "welcome": "{welcome_text}",
        "choose_category": "📂 Выберите категорию:",
        "cart_empty": "Корзина пуста.",
        "cart_title": "🛒 Ваш заказ:",
        "cart_total": "\nИтого: {total} {currency}",
        "cart_added": "✅ {name} (в корзине: {qty})",
        "cart_cleared": "Корзина очищена",
        "cart_empty_alert": "Корзина пуста!",
        "choose_type": "Как хотите получить заказ?",
        "enter_address": "📍 Напишите адрес доставки:",
        "order_accepted": "✅ Заказ #{id} принят!\nСумма: {total} {currency}\nМы сообщим, когда статус изменится.",
        "order_error": "Не удалось создать заказ. Попробуйте позже.",
        "api_error": "Сервис временно недоступен. Попробуйте позже.",
        "booking_guests": "На сколько гостей забронировать столик? (число)",
        "booking_guests_invalid": "Введите число, например: 4",
        "booking_datetime": "На какую дату и время? (формат: 2026-07-20 19:30)",
        "booking_created": "✅ Бронь #{id} создана на {guests} чел. Ждём подтверждения от заведения!",
        "booking_date_error": "Не получилось разобрать дату. Формат: 2026-07-20 19:30. Попробуйте снова.",
        "back": "⬅️ Назад",
        "item_caption": "📋 <b>{category}</b>\n\n🍽 <b>{name}</b>\n\n{description}\n\n💰 <b>{price} {currency}</b>",
        "item_caption_short": "📋 <b>{category}</b>\n\n🍽 <b>{name}</b>\n\n💰 <b>{price} {currency}</b>",
        "category_empty": "В категории <b>{category}</b> пока нет блюд.",
        "help": (
            "🤖 <b>{name}</b>\n\n"
            "Меню — просмотр каталога и оформление заказа.\n"
            "Корзина — текущий заказ.\n"
            "Забронировать — бронь столика.\n\n"
            "Просто нажимайте кнопки ниже!"
        ),
    },
    "uz": {
        "welcome": "{welcome_text}",
        "choose_category": "📂 Kategoriyani tanlang:",
        "cart_empty": "Savat bo'sh.",
        "cart_title": "🛒 Buyurtmangiz:",
        "cart_total": "\nJami: {total} {currency}",
        "cart_added": "✅ {name} (savatda: {qty})",
        "cart_cleared": "Savat tozalandi",
        "cart_empty_alert": "Savat bo'sh!",
        "choose_type": "Buyurtmani qanday olmoqchisiz?",
        "enter_address": "📍 Yetkazish manzilini yozing:",
        "order_accepted": "✅ Buyurtma #{id} qabul qilindi!\nSumma: {total} {currency}\nHolat o'zgarganda xabar beramiz.",
        "order_error": "Buyurtmani yaratib bo'lmadi. Keyinroq urinib ko'ring.",
        "api_error": "Xizmat vaqtincha mavjud emas. Keyinroq urinib ko'ring.",
        "booking_guests": "Nechta mehmon uchun stol bron qilmoqchisiz? (son kiriting)",
        "booking_guests_invalid": "Son kiriting, masalan: 4",
        "booking_datetime": "Qaysi sana va vaqt? (format: 2026-07-20 19:30)",
        "booking_created": "✅ Bron #{id} {guests} kishi uchun yaratildi. Tasdiqlashni kuting!",
        "booking_date_error": "Sanani tushunib bo'lmadi. Format: 2026-07-20 19:30. Qaytadan urinib ko'ring.",
        "back": "⬅️ Orqaga",
        "item_caption": "📋 <b>{category}</b>\n\n🍽 <b>{name}</b>\n\n{description}\n\n💰 <b>{price} {currency}</b>",
        "item_caption_short": "📋 <b>{category}</b>\n\n🍽 <b>{name}</b>\n\n💰 <b>{price} {currency}</b>",
        "category_empty": "<b>{category}</b> kategoriyasida hozircha taomlar yo'q.",
        "help": (
            "🤖 <b>{name}</b>\n\n"
            "Menyu — katalog va buyurtma berish.\n"
            "Savat — joriy buyurtma.\n"
            "Bron qilish — stol bron qilish.\n\n"
            "Pastdagi tugmalarni bosing!"
        ),
    },
}


def t(menu: dict, key: str, **kwargs) -> str:
    lang = menu.get("language", "ru")
    text = STRINGS.get(lang, STRINGS["ru"]).get(key, STRINGS["ru"].get(key, key))
    return text.format(**kwargs) if kwargs else text


def format_price(price: float | str) -> str:
    """Format price nicely (e.g. 45000.00 -> 45 000)"""
    try:
        price_val = float(price)
        if price_val.is_integer():
            return f"{int(price_val):,}".replace(",", " ")
        return f"{price_val:,.2f}".replace(",", " ")
    except (ValueError, TypeError):
        return str(price)


class OrderFlow(StatesGroup):
    browsing = State()
    choosing_type = State()
    entering_address = State()
    confirming = State()


class BookingFlow(StatesGroup):
    entering_guests = State()
    entering_datetime = State()
    confirming = State()


def cart_from_state(data: dict) -> dict:
    return data.get("cart", {})


def cart_total(cart: dict) -> float:
    return sum(i["price"] * i["qty"] for i in cart.values())


async def cleanup_menu_messages(bot: Bot, chat_id: int, state: FSMContext):
    """Delete previously sent menu item photo messages to keep the chat clean."""
    data = await state.get_data()
    msg_ids = data.get("menu_msg_ids", [])
    for mid in msg_ids:
        try:
            await bot.delete_message(chat_id, mid)
        except Exception:
            pass  # message might already be deleted
    await state.update_data(menu_msg_ids=[])


async def fetch_photo_bytes(url: str) -> bytes | None:
    """Download photo bytes locally since Telegram servers can't reach localhost in docker envs"""
    try:
        async with httpx.AsyncClient(timeout=5) as client:
            resp = await client.get(url)
            resp.raise_for_status()
            return resp.content
    except Exception as e:
        logger.error(f"Failed to fetch photo from {url}: {e}")
        return None


async def render_categories_kb(menu: dict) -> InlineKeyboardMarkup:
    buttons = [
        [InlineKeyboardButton(text=cat["name"], callback_data=f"cat:{cat['id']}")]
        for cat in menu["categories"]
    ]
    buttons.append([InlineKeyboardButton(text="🛒 " + ("Savat" if menu.get("language") == "uz" else "Корзина"), callback_data="cart:show")])
    if menu.get("booking_enabled"):
        label = "📅 Bron qilish" if menu.get("language") == "uz" else "📅 Забронировать столик"
        buttons.append([InlineKeyboardButton(text=label, callback_data="booking:start")])
    if WEB_APP_URL and WEB_APP_URL.startswith("https://"):
        from aiogram.types.web_app_info import WebAppInfo
        wa_label = "🍽 Открыть меню (Web)" if menu.get("language") == "ru" else "🍽 Menyuni ochish (Web)"
        buttons.insert(0, [InlineKeyboardButton(text=wa_label, web_app=WebAppInfo(url=WEB_APP_URL))])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def render_cart_kb(has_items: bool, menu: dict) -> InlineKeyboardMarkup:
    lang = menu.get("language", "ru")
    buttons = []
    if has_items:
        checkout_text = "✅ Buyurtma berish" if lang == "uz" else "✅ Оформить заказ"
        clear_text = "🗑 Savatni tozalash" if lang == "uz" else "🗑 Очистить корзину"
        buttons.append([InlineKeyboardButton(text=checkout_text, callback_data="checkout:start")])
        buttons.append([InlineKeyboardButton(text=clear_text, callback_data="cart:clear")])
    buttons.append([InlineKeyboardButton(text="⬅️", callback_data="menu:root")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def booking_back_kb(lang: str) -> InlineKeyboardMarkup:
    back = STRINGS.get(lang, STRINGS["ru"])["back"]
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=back, callback_data="booking:cancel")]
    ])


@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext):
    try:
        menu = await api_client.get_menu()
    except Exception:
        logger.exception("Failed to fetch menu from API")
        await message.answer("Сервис временно недоступен. Попробуйте позже.")
        return
    try:
        await api_client.get_or_create_customer(message.from_user.id, message.from_user.full_name or "")
    except Exception:
        logger.exception("Failed to get/create customer")
    await state.update_data(menu=menu, cart={}, menu_msg_ids=[])
    await state.set_state(OrderFlow.browsing)
    await message.answer(menu["welcome_text"], reply_markup=await render_categories_kb(menu))


@router.message(Command("help"))
async def cmd_help(message: Message, state: FSMContext):
    data = await state.get_data()
    menu = data.get("menu", {"language": "ru", "name": "RestoBot"})
    await message.answer(t(menu, "help", name=menu.get("name", "RestoBot")), parse_mode="HTML")


@router.callback_query(F.data == "menu:root")
async def show_root(callback: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    # Clean up any photo messages from category browsing
    await cleanup_menu_messages(callback.bot, callback.message.chat.id, state)
    await state.set_state(OrderFlow.browsing)
    try:
        await callback.message.edit_text(
            t(data["menu"], "choose_category"),
            reply_markup=await render_categories_kb(data["menu"]),
        )
    except Exception:
        # If the message can't be edited (e.g., it was a photo), send a new one
        await callback.message.answer(
            t(data["menu"], "choose_category"),
            reply_markup=await render_categories_kb(data["menu"]),
        )
    await callback.answer()


async def get_item_page_content(menu: dict, cat_id: int, item_index: int):
    category = next(c for c in menu["categories"] if c["id"] == cat_id)
    available_items = [i for i in category.get("items", []) if i.get("is_available", True)]
    
    if not available_items:
        return None, t(menu, "category_empty", category=category["name"]), None

    # Wrap around pagination
    total_items = len(available_items)
    item_index = item_index % total_items
    item = available_items[item_index]
    
    lang = menu.get("language", "ru")
    currency = menu.get("currency", "UZS")
    formatted_price = format_price(item["price"])

    desc = item.get("description", "")
    if desc and len(desc) > 150:
        desc = desc[:147] + "..."

    if desc:
        caption = t(menu, "item_caption", category=category["name"], name=item["name"], description=desc, price=formatted_price, currency=currency)
    else:
        caption = t(menu, "item_caption_short", category=category["name"], name=item["name"], price=formatted_price, currency=currency)

    buttons = []
    
    # Pagination Row (if more than 1 item)
    if total_items > 1:
        buttons.append([
            InlineKeyboardButton(text="⬅️", callback_data=f"page:{cat_id}:{item_index - 1}"),
            InlineKeyboardButton(text=f"{item_index + 1} / {total_items}", callback_data="ignore"),
            InlineKeyboardButton(text="➡️", callback_data=f"page:{cat_id}:{item_index + 1}"),
        ])
    
    # Add to Cart Row
    add_label = "➕ Savatga" if lang == "uz" else "➕ В корзину"
    buttons.append([
        InlineKeyboardButton(
            text=f"{add_label} ({formatted_price} {currency})",
            callback_data=f"add:{item['id']}{CD}{item['name']}{CD}{item['price']}"
        )
    ])
    
    # Navigation Row
    back_label = "⬅️ Kategoriyalar" if lang == "uz" else "⬅️ Категории"
    cart_label = "🛒 Savat" if lang == "uz" else "🛒 Корзина"
    buttons.append([
        InlineKeyboardButton(text=back_label, callback_data="menu:root"),
        InlineKeyboardButton(text=cart_label, callback_data="cart:show"),
    ])

    kb = InlineKeyboardMarkup(inline_keyboard=buttons)
    photo_url = api_client.get_photo_url(item.get("photo_url"))
    
    return photo_url, caption, kb


@router.callback_query(F.data.startswith("cat:"))
async def show_category(callback: CallbackQuery, state: FSMContext):
    cat_id = int(callback.data.split(":")[1])
    data = await state.get_data()
    menu = data["menu"]
    
    await cleanup_menu_messages(callback.bot, callback.message.chat.id, state)
    
    # Delete the root categories message
    try:
        await callback.message.delete()
    except Exception:
        pass

    photo_url, caption, kb = await get_item_page_content(menu, cat_id, 0)
    
    if not kb:
        # Empty category
        nav_kb = InlineKeyboardMarkup(inline_keyboard=[[
            InlineKeyboardButton(text="⬅️", callback_data="menu:root")
        ]])
        msg = await callback.message.answer(caption, parse_mode="HTML", reply_markup=nav_kb)
        await state.update_data(menu_msg_ids=[msg.message_id])
        await callback.answer()
        return

    msg = None
    if photo_url:
        photo_bytes = await fetch_photo_bytes(photo_url)
        if photo_bytes:
            msg = await callback.message.answer_photo(
                photo=BufferedInputFile(photo_bytes, filename="photo.jpg"),
                caption=caption,
                parse_mode="HTML",
                reply_markup=kb,
            )
            
    if not msg:
        # Fallback to text message if no photo or download failed
        msg = await callback.message.answer(
            caption,
            parse_mode="HTML",
            reply_markup=kb,
        )

    await state.update_data(menu_msg_ids=[msg.message_id])
    await callback.answer()


@router.callback_query(F.data.startswith("page:"))
async def show_page(callback: CallbackQuery, state: FSMContext):
    parts = callback.data.split(":")
    cat_id = int(parts[1])
    item_index = int(parts[2])
    
    data = await state.get_data()
    menu = data["menu"]
    
    photo_url, caption, kb = await get_item_page_content(menu, cat_id, item_index)
    
    # Check if the current message is a photo message or a text message
    has_photo = callback.message.photo is not None
    
    try:
        if photo_url:
            photo_bytes = await fetch_photo_bytes(photo_url)
            if photo_bytes:
                # Need to update media
                media = InputMediaPhoto(
                    media=BufferedInputFile(photo_bytes, filename="photo.jpg"),
                    caption=caption,
                    parse_mode="HTML"
                )
                if has_photo:
                    await callback.message.edit_media(media=media, reply_markup=kb)
                else:
                    # Message is currently text, can't edit media into it. Delete and resend.
                    await callback.message.delete()
                    msg = await callback.message.answer_photo(
                        photo=BufferedInputFile(photo_bytes, filename="photo.jpg"),
                        caption=caption,
                        parse_mode="HTML",
                        reply_markup=kb,
                    )
                    await state.update_data(menu_msg_ids=[msg.message_id])
            else:
                # Downgrade to text
                if has_photo:
                    await callback.message.delete()
                    msg = await callback.message.answer(caption, parse_mode="HTML", reply_markup=kb)
                    await state.update_data(menu_msg_ids=[msg.message_id])
                else:
                    await callback.message.edit_text(caption, parse_mode="HTML", reply_markup=kb)
        else:
            # Downgrade to text
            if has_photo:
                await callback.message.delete()
                msg = await callback.message.answer(caption, parse_mode="HTML", reply_markup=kb)
                await state.update_data(menu_msg_ids=[msg.message_id])
            else:
                await callback.message.edit_text(caption, parse_mode="HTML", reply_markup=kb)
    except Exception as e:
        logger.warning(f"Message edit failed: {e}")
        
    await callback.answer()


@router.callback_query(F.data == "ignore")
async def ignore_callback(callback: CallbackQuery):
    await callback.answer()


@router.callback_query(F.data.startswith("add:"))
async def add_to_cart(callback: CallbackQuery, state: FSMContext):
    payload = callback.data[len("add:"):]
    item_id, name, price = payload.split(CD, 2)
    data = await state.get_data()
    cart = cart_from_state(data)
    entry = cart.get(item_id, {"name": name, "price": float(price), "qty": 0})
    entry["qty"] += 1
    cart[item_id] = entry
    await state.update_data(cart=cart)
    await callback.answer(t(data["menu"], "cart_added", name=name, qty=entry["qty"]), show_alert=False)


@router.callback_query(F.data == "cart:show")
async def show_cart(callback: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    menu = data["menu"]
    cart = cart_from_state(data)

    # Clean up menu photo messages
    await cleanup_menu_messages(callback.bot, callback.message.chat.id, state)

    if not cart:
        text = t(menu, "cart_empty")
    else:
        lines = [f"  • {i['name']} x{i['qty']} = {format_price(i['price'] * i['qty'])}" for i in cart.values()]
        lines.append(t(menu, "cart_total", total=format_price(cart_total(cart)), currency=menu["currency"]))
        text = t(menu, "cart_title") + "\n" + "\n".join(lines)

    try:
        await callback.message.edit_text(text, reply_markup=render_cart_kb(bool(cart), menu))
    except Exception:
        await callback.message.answer(text, reply_markup=render_cart_kb(bool(cart), menu))
    await callback.answer()


@router.callback_query(F.data == "cart:clear")
async def clear_cart(callback: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    await state.update_data(cart={})
    await callback.answer(t(data["menu"], "cart_cleared"))
    await show_root(callback, state)


@router.callback_query(F.data == "checkout:start")
async def checkout_start(callback: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    menu = data["menu"]
    if not cart_from_state(data):
        await callback.answer(t(menu, "cart_empty_alert"), show_alert=True)
        return
    lang = menu.get("language", "ru")
    delivery = "🚚 Yetkazish" if lang == "uz" else "🚚 Доставка"
    pickup = "🏃 Olib ketish" if lang == "uz" else "🏃 Самовывоз"
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=delivery, callback_data="type:delivery")],
        [InlineKeyboardButton(text=pickup, callback_data="type:pickup")],
    ])
    await state.set_state(OrderFlow.choosing_type)
    try:
        await callback.message.edit_text(t(menu, "choose_type"), reply_markup=kb)
    except Exception:
        await callback.message.answer(t(menu, "choose_type"), reply_markup=kb)
    await callback.answer()


@router.callback_query(OrderFlow.choosing_type, F.data.startswith("type:"))
async def choose_type(callback: CallbackQuery, state: FSMContext):
    order_type = callback.data.split(":")[1]
    await state.update_data(order_type=order_type)
    data = await state.get_data()
    if order_type == "delivery":
        await state.set_state(OrderFlow.entering_address)
        try:
            await callback.message.edit_text(t(data["menu"], "enter_address"))
        except Exception:
            await callback.message.answer(t(data["menu"], "enter_address"))
    else:
        await finalize_order(callback.message, state, address="")
    await callback.answer()


@router.message(OrderFlow.entering_address)
async def enter_address(message: Message, state: FSMContext):
    await finalize_order(message, state, address=message.text)


async def finalize_order(message: Message, state: FSMContext, address: str):
    data = await state.get_data()
    menu = data["menu"]
    cart = cart_from_state(data)
    # Duplicate order protection: if cart is empty, user already submitted
    if not cart:
        return
    try:
        customer = await api_client.get_or_create_customer(message.chat.id, message.chat.full_name or "")
    except Exception:
        logger.exception("Failed to get customer")
        await message.answer(t(menu, "api_error"))
        return
    items = [{"menu_item": int(k), "quantity": v["qty"]} for k, v in cart.items()]
    # Clear cart immediately to prevent double-submit
    await state.update_data(cart={})
    try:
        order = await api_client.create_order(
            customer_id=customer["id"],
            items=items,
            order_type=data.get("order_type", "delivery"),
            delivery_address=address,
        )
    except Exception:
        logger.exception("Failed to create order")
        await message.answer(t(menu, "order_error"))
        return
    await state.set_state(OrderFlow.browsing)
    formatted_total = format_price(order["total_price"])
    await message.answer(t(menu, "order_accepted", id=order["id"], total=formatted_total, currency=menu["currency"]))


# ---- Booking flow with back button ----

@router.callback_query(F.data == "booking:start")
async def booking_start(callback: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    menu = data["menu"]
    lang = menu.get("language", "ru")

    # Clean up menu photo messages
    await cleanup_menu_messages(callback.bot, callback.message.chat.id, state)

    await state.set_state(BookingFlow.entering_guests)
    try:
        await callback.message.edit_text(
            t(menu, "booking_guests"),
            reply_markup=booking_back_kb(lang),
        )
    except Exception:
        await callback.message.answer(
            t(menu, "booking_guests"),
            reply_markup=booking_back_kb(lang),
        )
    await callback.answer()


@router.callback_query(F.data == "booking:cancel")
async def booking_cancel(callback: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    await state.set_state(OrderFlow.browsing)
    try:
        await callback.message.edit_text(t(data["menu"], "choose_category"), reply_markup=await render_categories_kb(data["menu"]))
    except Exception:
        await callback.message.answer(t(data["menu"], "choose_category"), reply_markup=await render_categories_kb(data["menu"]))
    await callback.answer()


@router.message(BookingFlow.entering_guests)
async def booking_guests(message: Message, state: FSMContext):
    data = await state.get_data()
    menu = data["menu"]
    lang = menu.get("language", "ru")
    if not message.text.isdigit() or int(message.text) < 1:
        await message.answer(t(menu, "booking_guests_invalid"))
        return
    await state.update_data(guests=int(message.text))
    await state.set_state(BookingFlow.entering_datetime)
    await message.answer(t(menu, "booking_datetime"), reply_markup=booking_back_kb(lang))


@router.message(BookingFlow.entering_datetime)
async def booking_datetime(message: Message, state: FSMContext):
    data = await state.get_data()
    menu = data["menu"]
    try:
        customer = await api_client.get_or_create_customer(message.chat.id, message.chat.full_name or "")
    except Exception:
        logger.exception("Failed to get customer for booking")
        await message.answer(t(menu, "api_error"))
        return
    date_time_iso = message.text.replace(" ", "T") + ":00"
    try:
        booking = await api_client.create_booking(
            customer_id=customer["id"], guests=data["guests"], date_time_iso=date_time_iso,
        )
    except Exception:
        await message.answer(t(menu, "booking_date_error"))
        return
    await state.set_state(OrderFlow.browsing)
    await message.answer(t(menu, "booking_created", id=booking["id"], guests=data["guests"]))


async def main():
    if not BOT_TOKEN:
        raise RuntimeError("BOT_TOKEN is not set in .env")
    bot = Bot(token=BOT_TOKEN)
    dp = Dispatcher(storage=MemoryStorage())
    dp.include_router(router)
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
