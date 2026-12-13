from django.contrib.auth.models import User
from django.db.models import Avg, Count, Max, Min, Q, Sum
from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import generics, permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Amenity, Hotel, Reservation, Room, RoomReview
from .serializers import CurrentUserSerializer, UserRegistrationSerializer


class UserRegisterView(generics.CreateAPIView):
    queryset = User.objects.all()
    serializer_class = UserRegistrationSerializer
    permission_classes = [permissions.AllowAny]


class CurrentUserProfileView(generics.RetrieveUpdateAPIView):
    serializer_class = CurrentUserSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_object(self):
        return self.request.user


class PlatformSummaryAPIView(APIView):
    permission_classes = [permissions.AllowAny]

    @extend_schema(
        summary="Podsumowanie statystyk platformy HotelHub",
        responses={200: OpenApiResponse(description="Zagregowane statystyki platformy")},
    )
    def get(self, request):
        room_metrics = Room.objects.filter(is_active=True).aggregate(
            total_active_rooms=Count("id"),
            average_room_price=Avg("price_per_night"),
            min_room_price=Min("price_per_night"),
            max_room_price=Max("price_per_night"),
        )
        reservation_metrics = Reservation.objects.aggregate(
            total_reservations=Count("id"),
            confirmed_reservations_count=Count("id", filter=Q(status__in=["confirmed", "checked_in", "checked_out"])),
            total_confirmed_revenue=Sum("total_price", filter=Q(status__in=["confirmed", "checked_in", "checked_out"])),
        )
        review_metrics = RoomReview.objects.aggregate(average_rating=Avg("rating"))

        avg_price = room_metrics["average_room_price"]
        min_price = room_metrics["min_room_price"]
        max_price = room_metrics["max_room_price"]
        total_revenue = reservation_metrics["total_confirmed_revenue"]
        avg_rating = review_metrics["average_rating"]

        return Response(
            {
                "total_hotels": Hotel.objects.count(),
                "total_active_rooms": room_metrics["total_active_rooms"],
                "amenities_count": Amenity.objects.count(),
                "total_reservations": reservation_metrics["total_reservations"],
                "confirmed_reservations_count": reservation_metrics["confirmed_reservations_count"],
                "average_room_price": round(float(avg_price), 2) if avg_price else 0.0,
                "min_room_price": round(float(min_price), 2) if min_price else 0.0,
                "max_room_price": round(float(max_price), 2) if max_price else 0.0,
                "total_confirmed_revenue_pln": round(float(total_revenue), 2) if total_revenue else 0.0,
                "average_review_rating": round(float(avg_rating), 2) if avg_rating is not None else None,
            },
            status=status.HTTP_200_OK,
        )
