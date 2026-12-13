from rest_framework import permissions

from .models import Reservation


class IsAdminOrReadOnly(permissions.BasePermission):
    message = "Tylko administratorzy mogą modyfikować słownik udogodnień."

    def has_permission(self, request, view):
        if request.method in permissions.SAFE_METHODS:
            return True
        return bool(request.user and request.user.is_staff)


class IsHotelOwnerOrReadOnly(permissions.BasePermission):
    message = "Nie jesteś właścicielem tego hotelu. Brak uprawnień do modyfikacji."

    def has_object_permission(self, request, view, obj):
        if request.method in permissions.SAFE_METHODS:
            return True
        return obj.owner == request.user or request.user.is_staff


class IsRoomOwnerOrReadOnly(permissions.BasePermission):
    message = "Nie jesteś właścicielem tego pokoju. Brak uprawnień do modyfikacji."

    def has_object_permission(self, request, view, obj):
        if request.method in permissions.SAFE_METHODS:
            return True
        return obj.owner == request.user or request.user.is_staff


class IsReservationGuestOrRoomOwner(permissions.BasePermission):
    message = "Dostęp do rezerwacji posiada wyłącznie gość lub właściciel pokoju."

    def has_object_permission(self, request, view, obj):
        if request.user.is_staff:
            return True
        return obj.guest == request.user or obj.room.owner == request.user


class IsReviewAuthorOrReadOnly(permissions.BasePermission):
    message = "Możesz modyfikować lub usuwać wyłącznie własne recenzje."

    def has_object_permission(self, request, view, obj):
        if request.method in permissions.SAFE_METHODS:
            return True
        return obj.user == request.user or request.user.is_staff


class HasReservationForRoom(permissions.BasePermission):
    message = "Możesz ocenić tylko ten pokój, na który posiadasz potwierdzoną lub zrealizowaną rezerwację."

    def has_permission(self, request, view):
        if request.method != "POST":
            return True
        raw_room_id = request.data.get("room")
        if raw_room_id in (None, ""):
            return True
        try:
            room_id = int(raw_room_id)
        except (TypeError, ValueError):
            return True
        return Reservation.objects.filter(
            room_id=room_id,
            guest=request.user,
            status__in=["confirmed", "checked_in", "checked_out"],
        ).exists()
