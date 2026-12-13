from datetime import date, timedelta

from django.db.models import Q
from django.utils import timezone
from drf_spectacular.utils import OpenApiParameter, OpenApiResponse, extend_schema
from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from .models import Amenity, Hotel, Reservation, Room, RoomReview
from .permissions import (
    HasReservationForRoom,
    IsAdminOrReadOnly,
    IsHotelOwnerOrReadOnly,
    IsReservationGuestOrRoomOwner,
    IsReviewAuthorOrReadOnly,
    IsRoomOwnerOrReadOnly,
)
from .serializers import (
    ACTIVE_RESERVATION_STATUSES,
    AmenitySerializer,
    HotelSerializer,
    ReservationSerializer,
    RoomListSerializer,
    RoomModelSerializer,
    RoomReviewSerializer,
)


class HotelViewSet(viewsets.ModelViewSet):
    queryset = Hotel.objects.select_related("owner").all()
    serializer_class = HotelSerializer
    permission_classes = [permissions.IsAuthenticatedOrReadOnly, IsHotelOwnerOrReadOnly]

    def perform_create(self, serializer):
        serializer.save(owner=self.request.user)

    def destroy(self, request, *args, **kwargs):
        hotel = self.get_object()
        if hotel.rooms.exists():
            return Response(
                {"error": "Nie można usunąć hotelu, do którego przypisane są pokoje."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return super().destroy(request, *args, **kwargs)

    @extend_schema(summary="Lista aktywnych pokoi w hotelu", responses={200: RoomListSerializer(many=True)})
    @action(detail=True, methods=["get"])
    def rooms(self, request, pk=None):
        hotel = self.get_object()
        rooms_qs = hotel.rooms.filter(is_active=True).select_related("hotel", "owner").prefetch_related("amenities")
        serializer = RoomListSerializer(rooms_qs, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)


class AmenityViewSet(viewsets.ModelViewSet):
    queryset = Amenity.objects.all()
    serializer_class = AmenitySerializer
    permission_classes = [IsAdminOrReadOnly]


class RoomViewSet(viewsets.ModelViewSet):
    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Room.objects.none()
        base_qs = Room.objects.select_related("hotel", "owner").prefetch_related("amenities")
        user = self.request.user
        if user.is_authenticated and user.is_staff:
            return base_qs.all()
        if user.is_authenticated:
            return base_qs.filter(Q(is_active=True) | Q(owner=user))
        return base_qs.filter(is_active=True)

    def get_serializer_class(self):
        if self.action in ["list", "available"]:
            return RoomListSerializer
        return RoomModelSerializer

    def get_permissions(self):
        if self.action in ["list", "retrieve", "available"]:
            permission_classes = [permissions.AllowAny]
        elif self.action == "create":
            permission_classes = [permissions.IsAuthenticated]
        else:
            permission_classes = [permissions.IsAuthenticated, IsRoomOwnerOrReadOnly]
        return [permission() for permission in permission_classes]

    def perform_create(self, serializer):
        serializer.save(owner=self.request.user)

    @extend_schema(
        summary="Wyszukiwanie wolnych pokoi w zadanym terminie",
        parameters=[
            OpenApiParameter(name="check_in", type=str, required=True),
            OpenApiParameter(name="check_out", type=str, required=True),
            OpenApiParameter(name="guests", type=int, required=False),
        ],
        responses={200: RoomListSerializer(many=True), 400: OpenApiResponse(description="Błędny zakres lub format dat")},
    )
    @action(detail=False, methods=["get"])
    def available(self, request):
        raw_check_in = request.query_params.get("check_in")
        raw_check_out = request.query_params.get("check_out")
        if not raw_check_in or not raw_check_out:
            return Response(
                {"error": "Parametry 'check_in' oraz 'check_out' (YYYY-MM-DD) są wymagane."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        try:
            check_in = date.fromisoformat(raw_check_in)
            check_out = date.fromisoformat(raw_check_out)
        except ValueError:
            return Response({"error": "Niepoprawny format daty. Użyj YYYY-MM-DD."}, status=status.HTTP_400_BAD_REQUEST)
        if check_out <= check_in:
            return Response(
                {"error": "Data wymeldowania musi być późniejsza niż data zameldowania."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        busy_room_ids = Reservation.objects.filter(
            status__in=ACTIVE_RESERVATION_STATUSES,
            check_in_date__lt=check_out,
            check_out_date__gt=check_in,
        ).values_list("room_id", flat=True)
        available_qs = self.get_queryset().filter(is_active=True).exclude(id__in=busy_room_ids)

        raw_guests = request.query_params.get("guests")
        if raw_guests is not None:
            try:
                guests = int(raw_guests)
                if guests < 1:
                    raise ValueError
            except ValueError:
                return Response({"error": "Parametr 'guests' musi być liczbą całkowitą >= 1."}, status=status.HTTP_400_BAD_REQUEST)
            available_qs = available_qs.filter(max_guests__gte=guests)

        serializer = self.get_serializer(available_qs, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)

    @extend_schema(
        summary="Przełączenie aktywności pokoju w ofercie",
        request=None,
        responses={200: OpenApiResponse(description="Status aktywności przełączony"), 403: OpenApiResponse(description="Brak uprawnień")},
    )
    @action(detail=True, methods=["post"])
    def toggle_active(self, request, pk=None):
        room = self.get_object()
        room.is_active = not room.is_active
        room.save(update_fields=["is_active", "updated_at"])
        state_text = "aktywowany" if room.is_active else "ukryty"
        return Response({"message": f"Pokój '{room.title}' został {state_text}.", "is_active": room.is_active}, status=status.HTTP_200_OK)


class ReservationViewSet(viewsets.ModelViewSet):
    serializer_class = ReservationSerializer
    permission_classes = [permissions.IsAuthenticated, IsReservationGuestOrRoomOwner]

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Reservation.objects.none()
        user = self.request.user
        base_qs = Reservation.objects.select_related("room", "room__hotel", "room__owner", "guest")
        if user.is_staff:
            return base_qs.all()
        return base_qs.filter(Q(guest=user) | Q(room__owner=user))

    def perform_create(self, serializer):
        room = serializer.validated_data["room"]
        nights = (serializer.validated_data["check_out_date"] - serializer.validated_data["check_in_date"]).days
        serializer.save(guest=self.request.user, total_price=room.price_per_night * nights)

    def destroy(self, request, *args, **kwargs):
        return Response(
            {"error": "Fizyczne usuwanie rezerwacji jest zablokowane. Użyj akcji /cancel/."},
            status=status.HTTP_405_METHOD_NOT_ALLOWED,
        )

    @extend_schema(
        summary="Zameldowanie gościa w pokoju (check-in)",
        request=None,
        responses={200: ReservationSerializer, 400: OpenApiResponse(description="Nieprawidłowy status rezerwacji"), 403: OpenApiResponse(description="Brak uprawnień")},
    )
    @action(detail=True, methods=["post"])
    def check_in(self, request, pk=None):
        reservation = self.get_object()
        if reservation.room.owner != request.user and not request.user.is_staff:
            return Response({"error": "Tylko właściciel pokoju może zameldować gościa."}, status=status.HTTP_403_FORBIDDEN)
        if reservation.status != "confirmed":
            return Response(
                {"error": f"Nie można zameldować rezerwacji o statusie '{reservation.status}'. Wymagany status 'confirmed'."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        reservation.status = "checked_in"
        reservation.save(update_fields=["status", "updated_at"])
        return Response(self.get_serializer(reservation).data, status=status.HTTP_200_OK)

    @extend_schema(
        summary="Anulowanie rezerwacji (z regułą czasową 24h)",
        request=None,
        responses={200: ReservationSerializer, 400: OpenApiResponse(description="Zbyt późne anulowanie lub zły status"), 403: OpenApiResponse(description="Brak uprawnień")},
    )
    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        reservation = self.get_object()
        if reservation.guest != request.user and not request.user.is_staff:
            return Response({"error": "Tylko autor rezerwacji może ją anulować."}, status=status.HTTP_403_FORBIDDEN)
        if reservation.status not in ("pending", "confirmed"):
            return Response({"error": f"Nie można anulować rezerwacji o statusie '{reservation.status}'."}, status=status.HTTP_400_BAD_REQUEST)
        if reservation.check_in_date <= timezone.localdate() + timedelta(days=1):
            return Response(
                {"error": "Nie można anulować rezerwacji na mniej niż 24 godziny przed dniem zameldowania."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        reservation.status = "cancelled"
        reservation.save(update_fields=["status", "updated_at"])
        return Response(self.get_serializer(reservation).data, status=status.HTTP_200_OK)


class RoomReviewViewSet(viewsets.ModelViewSet):
    serializer_class = RoomReviewSerializer

    def get_queryset(self):
        qs = RoomReview.objects.select_related("room", "room__hotel", "user").all()
        room_id = self.request.query_params.get("room")
        if room_id:
            try:
                qs = qs.filter(room_id=int(room_id))
            except (TypeError, ValueError):
                return qs.none()
        return qs

    def get_permissions(self):
        if self.action in ["list", "retrieve"]:
            permission_classes = [permissions.AllowAny]
        elif self.action == "create":
            permission_classes = [permissions.IsAuthenticated, HasReservationForRoom]
        else:
            permission_classes = [permissions.IsAuthenticated, IsReviewAuthorOrReadOnly]
        return [permission() for permission in permission_classes]

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)
