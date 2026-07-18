from decimal import Decimal
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from .models import Restaurant, Category, MenuItem, Customer, Order, OrderItem, Booking


@override_settings(
    REST_FRAMEWORK={},
    API_TOKEN="",
    CELERY_TASK_ALWAYS_EAGER=True,
    CELERY_TASK_EAGER_PROPAGATES=True,
)
class APITestBase(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.restaurant = Restaurant.objects.create(
            name="Test Cafe",
            telegram_bot_token="test-token-123",
            delivery_price=Decimal("5000.00"),
        )
        self.category = Category.objects.create(restaurant=self.restaurant, name="Food")
        self.item1 = MenuItem.objects.create(
            restaurant=self.restaurant, category=self.category,
            name="Burger", price=Decimal("15000.00"),
        )
        self.item2 = MenuItem.objects.create(
            restaurant=self.restaurant, category=self.category,
            name="Fries", price=Decimal("8000.00"),
        )
        self.customer = Customer.objects.create(
            restaurant=self.restaurant, telegram_id=123456, full_name="Test User",
        )


class RestaurantMenuTest(APITestBase):
    def test_get_menu(self):
        r = self.client.get(f"/api/restaurants/{self.restaurant.id}/")
        self.assertEqual(r.status_code, 200)
        data = r.json()
        self.assertEqual(data["name"], "Test Cafe")
        self.assertEqual(len(data["categories"]), 1)
        self.assertEqual(len(data["categories"][0]["items"]), 2)

    def test_inactive_restaurant_hidden(self):
        self.restaurant.is_active = False
        self.restaurant.save()
        r = self.client.get(f"/api/restaurants/{self.restaurant.id}/")
        self.assertEqual(r.status_code, 404)


class CustomerTest(APITestBase):
    def test_get_or_create(self):
        r = self.client.post("/api/customers/get_or_create/", {
            "restaurant": self.restaurant.id,
            "telegram_id": 999999,
            "full_name": "New User",
        }, format="json")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["full_name"], "New User")

    def test_get_existing(self):
        r = self.client.post("/api/customers/get_or_create/", {
            "restaurant": self.restaurant.id,
            "telegram_id": 123456,
        }, format="json")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["id"], self.customer.id)

    def test_missing_fields(self):
        r = self.client.post("/api/customers/get_or_create/", {
            "restaurant": self.restaurant.id,
        }, format="json")
        self.assertEqual(r.status_code, 400)


class OrderTest(APITestBase):
    def test_create_with_items(self):
        r = self.client.post("/api/orders/create_with_items/", {
            "restaurant": self.restaurant.id,
            "customer": self.customer.id,
            "order_type": "delivery",
            "items": [
                {"menu_item": self.item1.id, "quantity": 2},
                {"menu_item": self.item2.id, "quantity": 1},
            ],
        }, format="json")
        self.assertEqual(r.status_code, 201)
        data = r.json()
        # 15000*2 + 8000*1 + 5000 delivery = 43000
        self.assertEqual(Decimal(data["total_price"]), Decimal("43000.00"))
        self.assertEqual(len(data["items"]), 2)

    def test_empty_items_rejected(self):
        r = self.client.post("/api/orders/create_with_items/", {
            "restaurant": self.restaurant.id,
            "customer": self.customer.id,
            "items": [],
        }, format="json")
        self.assertEqual(r.status_code, 400)

    def test_set_status_valid(self):
        order = Order.objects.create(
            restaurant=self.restaurant, customer=self.customer,
        )
        r = self.client.post(f"/api/orders/{order.id}/set_status/", {
            "status": "cooking",
        }, format="json")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["status"], "cooking")

    def test_set_status_invalid(self):
        order = Order.objects.create(
            restaurant=self.restaurant, customer=self.customer,
        )
        r = self.client.post(f"/api/orders/{order.id}/set_status/", {
            "status": "unknown",
        }, format="json")
        self.assertEqual(r.status_code, 400)

    def test_pickup_no_delivery_fee(self):
        r = self.client.post("/api/orders/create_with_items/", {
            "restaurant": self.restaurant.id,
            "customer": self.customer.id,
            "order_type": "pickup",
            "items": [{"menu_item": self.item1.id, "quantity": 1}],
        }, format="json")
        self.assertEqual(r.status_code, 201)
        self.assertEqual(Decimal(r.json()["total_price"]), Decimal("15000.00"))


class BookingTest(APITestBase):
    def test_create_booking(self):
        r = self.client.post("/api/bookings/", {
            "restaurant": self.restaurant.id,
            "customer": self.customer.id,
            "guests": 4,
            "date_time": "2026-08-01T19:00:00Z",
        }, format="json")
        self.assertEqual(r.status_code, 201)
        self.assertEqual(r.json()["status"], "pending")

    def test_get_booking(self):
        booking = Booking.objects.create(
            restaurant=self.restaurant, customer=self.customer,
            guests=2, date_time="2026-08-01T19:00:00Z",
        )
        r = self.client.get(f"/api/bookings/{booking.id}/")
        self.assertEqual(r.status_code, 200)

    def test_set_status_valid(self):
        booking = Booking.objects.create(
            restaurant=self.restaurant, customer=self.customer,
            guests=2, date_time="2026-08-01T19:00:00Z",
        )
        r = self.client.post(f"/api/bookings/{booking.id}/set_status/", {
            "status": "confirmed",
        }, format="json")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["status"], "confirmed")

    def test_set_status_invalid(self):
        booking = Booking.objects.create(
            restaurant=self.restaurant, customer=self.customer,
            guests=2, date_time="2026-08-01T19:00:00Z",
        )
        r = self.client.post(f"/api/bookings/{booking.id}/set_status/", {
            "status": "garbage",
        }, format="json")
        self.assertEqual(r.status_code, 400)
