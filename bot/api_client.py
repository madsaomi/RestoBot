"""
Thin async HTTP client the bot uses to talk to the Django API.
Keeping the bot decoupled from Django ORM means the same bot code
works no matter how the backend is deployed.
"""
import logging
import os
import httpx

logger = logging.getLogger(__name__)

API_BASE = os.getenv("API_BASE_URL", "http://localhost:8000/api")
RESTAURANT_ID = int(os.getenv("RESTAURANT_ID", "1"))
API_TOKEN = os.getenv("API_TOKEN", "")

# Base URL of the Django site — used to build absolute media URLs for photos.
# Defaults to deriving from API_BASE_URL (strip "/api" suffix).
_api_base_stripped = API_BASE.rstrip("/")
if _api_base_stripped.endswith("/api"):
    _api_base_stripped = _api_base_stripped[:-4]
SITE_BASE_URL = os.getenv("SITE_BASE_URL", _api_base_stripped).rstrip("/")


def _headers() -> dict:
    if API_TOKEN:
        return {"Authorization": f"Bearer {API_TOKEN}"}
    return {}


def get_photo_url(photo_url_or_path: str | None) -> str | None:
    """Convert a relative or absolute photo URL from the API into a full URL the bot can fetch."""
    if not photo_url_or_path:
        return None
    if photo_url_or_path.startswith(("http://", "https://")):
        return photo_url_or_path
    # Relative path like /media/menu/photo.jpg
    return f"{SITE_BASE_URL}{photo_url_or_path}"


async def get_menu():
    async with httpx.AsyncClient(timeout=10) as client:
        r = await client.get(f"{API_BASE}/restaurants/{RESTAURANT_ID}/", headers=_headers())
        r.raise_for_status()
        return r.json()


async def get_or_create_customer(telegram_id: int, full_name: str, phone: str = ""):
    async with httpx.AsyncClient(timeout=10) as client:
        r = await client.post(
            f"{API_BASE}/customers/get_or_create/",
            headers=_headers(),
            json={
                "restaurant": RESTAURANT_ID,
                "telegram_id": telegram_id,
                "full_name": full_name,
                "phone": phone,
            },
        )
        r.raise_for_status()
        return r.json()


async def create_order(customer_id: int, items: list, order_type: str, delivery_address: str = "", comment: str = ""):
    async with httpx.AsyncClient(timeout=10) as client:
        r = await client.post(
            f"{API_BASE}/orders/create_with_items/",
            headers=_headers(),
            json={
                "restaurant": RESTAURANT_ID,
                "customer": customer_id,
                "order_type": order_type,
                "delivery_address": delivery_address,
                "comment": comment,
                "items": items,
            },
        )
        r.raise_for_status()
        return r.json()


async def create_booking(customer_id: int, guests: int, date_time_iso: str, comment: str = ""):
    async with httpx.AsyncClient(timeout=10) as client:
        r = await client.post(
            f"{API_BASE}/bookings/",
            headers=_headers(),
            json={
                "restaurant": RESTAURANT_ID,
                "customer": customer_id,
                "guests": guests,
                "date_time": date_time_iso,
                "comment": comment,
            },
        )
        r.raise_for_status()
        return r.json()
