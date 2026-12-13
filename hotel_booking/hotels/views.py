from datetime import date, timedelta

from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from .forms import RegisterForm
from .models import Hotel, Reservation, Room, RoomReview, UserProfile


def room_list(request):
    rooms = Room.objects.filter(is_active=True).select_related("hotel", "owner").prefetch_related("amenities")
    query = request.GET.get("q", "").strip()
    if query:
        rooms = rooms.filter(
            Q(title__icontains=query) | Q(hotel__name__icontains=query) | Q(hotel__city__icontains=query)
        )
    return render(request, "hotels/room_list.html", {"rooms": rooms, "hotels": Hotel.objects.all(), "q": query})


def room_detail(request, slug):
    room = get_object_or_404(
        Room.objects.select_related("hotel", "owner").prefetch_related("amenities"),
        slug=slug,
        is_active=True,
    )
    related_rooms = (
        Room.objects.filter(hotel=room.hotel, is_active=True)
        .exclude(id=room.id)
        .select_related("hotel", "owner")
        .prefetch_related("amenities")[:3]
    )
    reviews = room.reviews.select_related("user").all()
    today = timezone.localdate()
    tomorrow = today + timedelta(days=1)

    has_reservation = False
    already_reviewed = False
    if request.user.is_authenticated:
        has_reservation = Reservation.objects.filter(
            room=room,
            guest=request.user,
            status__in=["confirmed", "checked_in", "checked_out"],
        ).exists()
        already_reviewed = RoomReview.objects.filter(room=room, user=request.user).exists()

    return render(
        request,
        "hotels/room_detail.html",
        {
            "room": room,
            "related_rooms": related_rooms,
            "reviews": reviews,
            "today": today,
            "tomorrow": tomorrow,
            "has_reservation": has_reservation,
            "already_reviewed": already_reviewed,
            "can_review": has_reservation and not already_reviewed,
        },
    )


def rooms_by_hotel(request, hotel_slug):
    hotel = get_object_or_404(Hotel, slug=hotel_slug)
    rooms = hotel.rooms.filter(is_active=True).select_related("hotel", "owner").prefetch_related("amenities")
    return render(request, "hotels/room_list.html", {"rooms": rooms, "hotels": Hotel.objects.all(), "current_hotel": hotel})


def register_view(request):
    if request.user.is_authenticated:
        return redirect("hotels:room-list")
    if request.method == "POST":
        form = RegisterForm(request.POST)
        if form.is_valid():
            user = form.save()
            UserProfile.objects.get_or_create(user=user)
            login(request, user)
            messages.success(request, "Konto zostało utworzone i jesteś zalogowany.")
            return redirect("hotels:room-list")
    else:
        form = RegisterForm()
    return render(request, "hotels/register.html", {"form": form})


@login_required
@require_POST
def book_room_view(request, slug):
    room = get_object_or_404(Room, slug=slug, is_active=True)
    try:
        check_in = date.fromisoformat(request.POST.get("check_in_date", ""))
        check_out = date.fromisoformat(request.POST.get("check_out_date", ""))
        guests_count = int(request.POST.get("guests_count", 1))
    except ValueError:
        messages.error(request, "Podaj poprawne daty i liczbę gości.")
        return redirect("hotels:room-detail", slug=room.slug)

    if check_in < timezone.localdate():
        messages.error(request, "Data zameldowania nie może być z przeszłości.")
        return redirect("hotels:room-detail", slug=room.slug)
    if check_out <= check_in:
        messages.error(request, "Data wymeldowania musi być późniejsza niż data zameldowania.")
        return redirect("hotels:room-detail", slug=room.slug)

    nights = (check_out - check_in).days
    if nights > 30:
        messages.error(request, "Maksymalna długość pojedynczej rezerwacji wynosi 30 nocy.")
        return redirect("hotels:room-detail", slug=room.slug)
    if guests_count < 1 or guests_count > room.max_guests:
        messages.error(request, f"Liczba gości musi wynosić od 1 do {room.max_guests}.")
        return redirect("hotels:room-detail", slug=room.slug)

    has_conflict = Reservation.objects.filter(
        room=room,
        status__in=["pending", "confirmed", "checked_in"],
        check_in_date__lt=check_out,
        check_out_date__gt=check_in,
    ).exists()
    if has_conflict:
        messages.error(request, "Wybrany pokój jest już zarezerwowany w tym przedziale dat.")
        return redirect("hotels:room-detail", slug=room.slug)

    total_price = room.price_per_night * nights
    Reservation.objects.create(
        room=room,
        guest=request.user,
        check_in_date=check_in,
        check_out_date=check_out,
        guests_count=guests_count,
        total_price=total_price,
        special_requests=request.POST.get("special_requests", "").strip(),
        status="confirmed",
    )
    messages.success(request, f"Zarezerwowano pokój pomyślnie ({nights} noce/nocy, {total_price} PLN).")
    return redirect("hotels:my-reservations")


@login_required
def my_reservations(request):
    reservations = Reservation.objects.filter(guest=request.user).select_related("room", "room__hotel")
    min_cancel_date = timezone.localdate() + timedelta(days=1)
    return render(
        request,
        "hotels/my_reservations.html",
        {"reservations": reservations, "min_cancel_date": min_cancel_date},
    )


@login_required
@require_POST
def cancel_reservation_view(request, pk):
    reservation = get_object_or_404(Reservation, pk=pk, guest=request.user)
    if reservation.status not in ("pending", "confirmed"):
        messages.error(request, "Nie można anulować tej rezerwacji w obecnym statusie.")
        return redirect("hotels:my-reservations")
    if reservation.check_in_date <= timezone.localdate() + timedelta(days=1):
        messages.error(request, "Nie można anulować rezerwacji na mniej niż 24 godziny przed dniem zameldowania.")
        return redirect("hotels:my-reservations")

    reservation.status = "cancelled"
    reservation.save(update_fields=["status", "updated_at"])
    messages.success(request, "Rezerwacja została anulowana.")
    return redirect("hotels:my-reservations")


@login_required
@require_POST
def add_review_view(request, slug):
    room = get_object_or_404(Room, slug=slug, is_active=True)
    has_reservation = Reservation.objects.filter(
        room=room,
        guest=request.user,
        status__in=["confirmed", "checked_in", "checked_out"],
    ).exists()
    if not has_reservation:
        messages.error(request, "Możesz ocenić tylko pokój, na który posiadasz potwierdzoną lub zrealizowaną rezerwację.")
        return redirect("hotels:room-detail", slug=room.slug)

    if RoomReview.objects.filter(room=room, user=request.user).exists():
        messages.error(request, "Wystawiłeś już recenzję dla tego pokoju.")
        return redirect("hotels:room-detail", slug=room.slug)

    try:
        rating = int(request.POST.get("rating", 0))
    except ValueError:
        rating = 0
    comment = request.POST.get("comment", "").strip()
    if rating < 1 or rating > 5 or not comment:
        messages.error(request, "Wybierz ocenę od 1 do 5 oraz wpisz treść opinii.")
        return redirect("hotels:room-detail", slug=room.slug)

    RoomReview.objects.create(room=room, user=request.user, rating=rating, comment=comment)
    messages.success(request, "Dziękujemy! Twoja opinia została dodana.")
    return redirect("hotels:room-detail", slug=room.slug)
