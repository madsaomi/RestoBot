from rest_framework.routers import DefaultRouter
from .views import RestaurantMenuView, CustomerViewSet, OrderViewSet, BookingViewSet

router = DefaultRouter()
router.register("restaurants", RestaurantMenuView, basename="restaurant")
router.register("customers", CustomerViewSet, basename="customer")
router.register("orders", OrderViewSet, basename="order")
router.register("bookings", BookingViewSet, basename="booking")

urlpatterns = router.urls
