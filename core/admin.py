from django.contrib import admin
from .models import Restaurant, Category, MenuItem, Customer, Order, OrderItem, Booking


class MenuItemInline(admin.TabularInline):
    model = MenuItem
    extra = 1


@admin.register(Restaurant)
class RestaurantAdmin(admin.ModelAdmin):
    list_display = ("name", "language", "currency", "delivery_enabled", "booking_enabled", "is_active")
    list_filter = ("is_active", "language")


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "restaurant", "order")
    list_filter = ("restaurant",)
    inlines = [MenuItemInline]


@admin.register(MenuItem)
class MenuItemAdmin(admin.ModelAdmin):
    list_display = ("name", "restaurant", "category", "price", "is_available")
    list_filter = ("restaurant", "category", "is_available")
    search_fields = ("name",)


@admin.register(Customer)
class CustomerAdmin(admin.ModelAdmin):
    list_display = ("full_name", "telegram_id", "phone", "restaurant")
    list_filter = ("restaurant",)


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ("id", "restaurant", "customer", "order_type", "status", "total_price", "is_paid", "created_at")
    list_filter = ("status", "order_type", "is_paid", "restaurant")
    search_fields = ("customer__full_name", "customer__phone", "id")
    date_hierarchy = "created_at"
    list_editable = ("status", "is_paid")
    inlines = [OrderItemInline]


@admin.register(Booking)
class BookingAdmin(admin.ModelAdmin):
    list_display = ("id", "restaurant", "customer", "guests", "date_time", "status")
    list_filter = ("restaurant", "status")
