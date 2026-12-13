from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .cbv_views import PlatformSummaryAPIView
from .viewsets import (
    AmenityViewSet,
    HotelViewSet,
    ReservationViewSet,
    RoomReviewViewSet,
    RoomViewSet,
)

router = DefaultRouter()
router.register(r"hotels", HotelViewSet, basename="api-hotel")
router.register(r"amenities", AmenityViewSet, basename="api-amenity")
router.register(r"rooms", RoomViewSet, basename="api-room")
router.register(r"reservations", ReservationViewSet, basename="api-reservation")
router.register(r"reviews", RoomReviewViewSet, basename="api-review")

urlpatterns = [
    path("summary/", PlatformSummaryAPIView.as_view(), name="api-summary"),
    path("", include(router.urls)),
]
