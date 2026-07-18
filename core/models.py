from django.db import models


class Restaurant(models.Model):
    """
    One row per client. All per-client customization lives here and in .env,
    not in code — this is what makes the project a reusable template.
    """
    name = models.CharField(max_length=150)
    telegram_bot_token = models.CharField(max_length=100, unique=True)
    language = models.CharField(
        max_length=5, choices=[("ru", "Русский"), ("uz", "O'zbekcha")], default="ru"
    )
    welcome_text = models.TextField(default="Добро пожаловать!")
    logo = models.ImageField(upload_to="logos/", blank=True, null=True)
    currency = models.CharField(max_length=10, default="UZS")

    delivery_enabled = models.BooleanField(default=True)
    delivery_price = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    booking_enabled = models.BooleanField(default=True)

    payme_merchant_id = models.CharField(max_length=100, blank=True)
    click_merchant_id = models.CharField(max_length=100, blank=True)

    manager_chat_id = models.CharField(max_length=50, blank=True, help_text="Telegram chat ID for manager notifications")

    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name


class Category(models.Model):
    restaurant = models.ForeignKey(Restaurant, related_name="categories", on_delete=models.CASCADE)
    name = models.CharField(max_length=100)
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["order", "id"]

    def __str__(self):
        return f"{self.restaurant.name} / {self.name}"


class MenuItem(models.Model):
    restaurant = models.ForeignKey(Restaurant, related_name="menu_items", on_delete=models.CASCADE)
    category = models.ForeignKey(Category, related_name="items", on_delete=models.CASCADE)
    name = models.CharField(max_length=150)
    description = models.TextField(blank=True)
    price = models.DecimalField(max_digits=10, decimal_places=2)
    photo = models.ImageField(upload_to="menu/", blank=True, null=True)
    is_available = models.BooleanField(default=True)

    class Meta:
        indexes = [
            models.Index(fields=["restaurant", "category"]),
        ]

    def __str__(self):
        return f"{self.name} ({self.price})"


class Customer(models.Model):
    restaurant = models.ForeignKey(Restaurant, related_name="customers", on_delete=models.CASCADE)
    telegram_id = models.BigIntegerField()
    full_name = models.CharField(max_length=150, blank=True)
    phone = models.CharField(max_length=20, blank=True)

    class Meta:
        unique_together = ("restaurant", "telegram_id")

    def __str__(self):
        return self.full_name or str(self.telegram_id)


class Order(models.Model):
    STATUS_NEW = "new"
    STATUS_CONFIRMED = "confirmed"
    STATUS_COOKING = "cooking"
    STATUS_DELIVERING = "delivering"
    STATUS_DONE = "done"
    STATUS_CANCELLED = "cancelled"
    STATUS_CHOICES = [
        (STATUS_NEW, "Новый"),
        (STATUS_CONFIRMED, "Подтверждён"),
        (STATUS_COOKING, "Готовится"),
        (STATUS_DELIVERING, "В пути"),
        (STATUS_DONE, "Доставлен"),
        (STATUS_CANCELLED, "Отменён"),
    ]

    TYPE_DELIVERY = "delivery"
    TYPE_PICKUP = "pickup"
    TYPE_CHOICES = [(TYPE_DELIVERY, "Доставка"), (TYPE_PICKUP, "Самовывоз")]

    restaurant = models.ForeignKey(Restaurant, related_name="orders", on_delete=models.CASCADE)
    customer = models.ForeignKey(Customer, related_name="orders", on_delete=models.CASCADE)
    order_type = models.CharField(max_length=10, choices=TYPE_CHOICES, default=TYPE_DELIVERY)
    status = models.CharField(max_length=15, choices=STATUS_CHOICES, default=STATUS_NEW)
    delivery_address = models.CharField(max_length=255, blank=True)
    comment = models.TextField(blank=True)
    total_price = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    is_paid = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=["restaurant", "status"]),
            models.Index(fields=["customer", "-created_at"]),
        ]

    def recalc_total(self):
        total = sum(i.price * i.quantity for i in self.items.all())
        if self.order_type == self.TYPE_DELIVERY:
            total += self.restaurant.delivery_price
        self.total_price = total
        self.save(update_fields=["total_price"])

    def __str__(self):
        return f"Order #{self.id} — {self.restaurant.name} ({self.get_status_display()})"


class OrderItem(models.Model):
    order = models.ForeignKey(Order, related_name="items", on_delete=models.CASCADE)
    menu_item = models.ForeignKey(MenuItem, on_delete=models.PROTECT)
    quantity = models.PositiveIntegerField(default=1)
    price = models.DecimalField(max_digits=10, decimal_places=2)  # snapshot at order time

    def __str__(self):
        return f"{self.menu_item.name} x{self.quantity}"


class Booking(models.Model):
    STATUS_PENDING = "pending"
    STATUS_CONFIRMED = "confirmed"
    STATUS_CANCELLED = "cancelled"
    STATUS_CHOICES = [
        (STATUS_PENDING, "Ожидает"),
        (STATUS_CONFIRMED, "Подтверждена"),
        (STATUS_CANCELLED, "Отменена"),
    ]

    restaurant = models.ForeignKey(Restaurant, related_name="bookings", on_delete=models.CASCADE)
    customer = models.ForeignKey(Customer, related_name="bookings", on_delete=models.CASCADE)
    guests = models.PositiveIntegerField(default=2)
    date_time = models.DateTimeField()
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default=STATUS_PENDING)
    comment = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [
            models.Index(fields=["restaurant", "status"]),
            models.Index(fields=["restaurant", "date_time"]),
        ]

    def __str__(self):
        return f"Booking #{self.id} — {self.restaurant.name} @ {self.date_time}"
