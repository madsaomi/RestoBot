from rest_framework import viewsets, mixins, status
from rest_framework.decorators import action
from rest_framework.response import Response
from django.db import transaction
from django.shortcuts import get_object_or_404

from .models import Restaurant, Customer, Order, OrderItem, MenuItem, Booking
from .serializers import (
    RestaurantMenuSerializer, CustomerSerializer, OrderSerializer, BookingSerializer,
)


class RestaurantMenuView(viewsets.ReadOnlyModelViewSet):
    """GET /api/restaurants/{id}/  -> full menu tree, used by the bot to render the catalog."""
    queryset = Restaurant.objects.filter(is_active=True).prefetch_related("categories__items")
    serializer_class = RestaurantMenuSerializer


class CustomerViewSet(mixins.CreateModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    """The bot calls this with a telegram_id to get-or-create a customer record."""
    queryset = Customer.objects.all()
    serializer_class = CustomerSerializer

    @action(detail=False, methods=["post"])
    def get_or_create(self, request):
        restaurant_id = request.data.get("restaurant")
        telegram_id = request.data.get("telegram_id")
        if not restaurant_id or not telegram_id:
            return Response(
                {"error": "restaurant and telegram_id are required"},
                status=status.HTTP_400_BAD_REQUEST,
            )
        customer, _ = Customer.objects.get_or_create(
            restaurant_id=restaurant_id,
            telegram_id=telegram_id,
            defaults={
                "full_name": request.data.get("full_name", ""),
                "phone": request.data.get("phone", ""),
            },
        )
        return Response(CustomerSerializer(customer).data)


class OrderViewSet(mixins.CreateModelMixin, mixins.RetrieveModelMixin,
                    mixins.ListModelMixin, viewsets.GenericViewSet):
    queryset = Order.objects.select_related("customer").prefetch_related("items__menu_item")
    serializer_class = OrderSerializer

    @action(detail=False, methods=["post"])
    def create_with_items(self, request):
        """
        Body: {restaurant, customer, order_type, delivery_address, comment,
               items: [{menu_item, quantity}]}
        This is the single call the bot makes when the user confirms the cart.
        """
        data = request.data
        restaurant_id = data.get("restaurant")
        customer_id = data.get("customer")
        items = data.get("items", [])
        if not restaurant_id or not customer_id:
            return Response(
                {"error": "restaurant and customer are required"},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if not isinstance(items, list) or not items:
            return Response(
                {"error": "items list is required and must not be empty"},
                status=status.HTTP_400_BAD_REQUEST,
            )
        customer = get_object_or_404(Customer, pk=customer_id, restaurant_id=restaurant_id)
        parsed_items = []
        for item in items:
            menu_item_id = item.get("menu_item") if isinstance(item, dict) else None
            quantity = item.get("quantity") if isinstance(item, dict) else None
            if not menu_item_id or isinstance(quantity, bool) or not isinstance(quantity, int) or quantity < 1:
                return Response(
                    {"error": "each item requires menu_item and positive integer quantity"},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            parsed_items.append((menu_item_id, quantity))
        with transaction.atomic():
            order = Order.objects.create(
                restaurant_id=restaurant_id,
                customer=customer,
                order_type=data.get("order_type", Order.TYPE_DELIVERY),
                delivery_address=data.get("delivery_address", ""),
                comment=data.get("comment", ""),
            )
            created_items = []
            for menu_item_id, quantity in parsed_items:
                menu_item = get_object_or_404(MenuItem, pk=menu_item_id, restaurant_id=restaurant_id)
                created_items.append(OrderItem(
                    order=order,
                    menu_item=menu_item,
                    quantity=quantity,
                    price=menu_item.price,
                ))
            OrderItem.objects.bulk_create(created_items)
            order.recalc_total()
            
        from .tasks import notify_new_order
        notify_new_order.delay(order.id)
        
        response_data = OrderSerializer(order).data
        if order.restaurant.payme_merchant_id:
            # Placeholder for actual Payme URL generation
            # Real implementation would use base64 encoded m=merchant_id;ac.order_id=order.id;a=amount
            response_data["payment_url"] = f"https://checkout.paycom.uz/mock?m={order.restaurant.payme_merchant_id}&order={order.id}"
            
        return Response(response_data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"])
    def set_status(self, request, pk=None):
        order = self.get_object()
        new_status = request.data.get("status")
        valid_statuses = {c[0] for c in Order.STATUS_CHOICES}
        if new_status not in valid_statuses:
            return Response(
                {"error": f"Invalid status. Allowed: {sorted(valid_statuses)}"},
                status=status.HTTP_400_BAD_REQUEST,
            )
        order.status = new_status
        order.save(update_fields=["status"])
        # Fire async notification (non-blocking)
        from .tasks import notify_order_status_change
        notify_order_status_change.delay(order.id, new_status)
        return Response(OrderSerializer(order).data)


class BookingViewSet(mixins.CreateModelMixin, mixins.RetrieveModelMixin,
                     mixins.ListModelMixin, viewsets.GenericViewSet):
    queryset = Booking.objects.select_related("customer")
    serializer_class = BookingSerializer

    @action(detail=True, methods=["post"])
    def set_status(self, request, pk=None):
        booking = self.get_object()
        new_status = request.data.get("status")
        valid_statuses = {c[0] for c in Booking.STATUS_CHOICES}
        if new_status not in valid_statuses:
            return Response(
                {"error": f"Invalid status. Allowed: {sorted(valid_statuses)}"},
                status=status.HTTP_400_BAD_REQUEST,
            )
        booking.status = new_status
        booking.save(update_fields=["status"])
        from .tasks import notify_booking_status_change
        notify_booking_status_change.delay(booking.id, new_status)
        return Response(BookingSerializer(booking).data)


from django.views.generic import TemplateView
from django.db.models import Prefetch

class IndexView(TemplateView):
    template_name = "core/index.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        restaurant = Restaurant.objects.filter(is_active=True).first()
        context['restaurant'] = restaurant
        if restaurant:
            context['categories'] = restaurant.categories.prefetch_related(
                Prefetch('items', queryset=MenuItem.objects.filter(is_available=True))
            )
        return context
