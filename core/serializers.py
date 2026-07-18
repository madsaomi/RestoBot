from rest_framework import serializers
from .models import Restaurant, Category, MenuItem, Customer, Order, OrderItem, Booking


class MenuItemSerializer(serializers.ModelSerializer):
    photo_url = serializers.SerializerMethodField()

    class Meta:
        model = MenuItem
        fields = ["id", "name", "description", "price", "is_available", "category", "photo_url"]

    def get_photo_url(self, obj):
        if obj.photo:
            request = self.context.get("request")
            if request:
                return request.build_absolute_uri(obj.photo.url)
            return obj.photo.url
        return None


class CategorySerializer(serializers.ModelSerializer):
    items = MenuItemSerializer(many=True, read_only=True)

    class Meta:
        model = Category
        fields = ["id", "name", "order", "items"]


class RestaurantMenuSerializer(serializers.ModelSerializer):
    """Everything the bot needs to render the catalog for one restaurant."""
    categories = CategorySerializer(many=True, read_only=True)

    class Meta:
        model = Restaurant
        fields = [
            "id", "name", "language", "welcome_text", "currency",
            "delivery_enabled", "delivery_price", "booking_enabled", "categories",
        ]


class OrderItemSerializer(serializers.ModelSerializer):
    name = serializers.CharField(source="menu_item.name", read_only=True)

    class Meta:
        model = OrderItem
        fields = ["menu_item", "name", "quantity", "price"]


class OrderSerializer(serializers.ModelSerializer):
    items = OrderItemSerializer(many=True, read_only=True)

    class Meta:
        model = Order
        fields = [
            "id", "restaurant", "customer", "order_type", "status",
            "delivery_address", "comment", "total_price", "is_paid",
            "created_at", "items",
        ]
        read_only_fields = ["status", "total_price", "is_paid", "created_at"]


class CustomerSerializer(serializers.ModelSerializer):
    class Meta:
        model = Customer
        fields = ["id", "restaurant", "telegram_id", "full_name", "phone"]


class BookingSerializer(serializers.ModelSerializer):
    class Meta:
        model = Booking
        fields = ["id", "restaurant", "customer", "guests", "date_time", "status", "comment"]
        read_only_fields = ["status"]
