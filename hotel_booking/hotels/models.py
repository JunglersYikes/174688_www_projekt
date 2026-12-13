import uuid
from decimal import Decimal

from django.contrib.auth.models import User
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models


class Hotel(models.Model):
    name = models.CharField(max_length=150, unique=True, verbose_name="Nazwa hotelu")
    slug = models.SlugField(max_length=170, unique=True, verbose_name="Slug (URL)")
    owner = models.ForeignKey(User, on_delete=models.CASCADE, related_name="owned_hotels", verbose_name="Właściciel")
    city = models.CharField(max_length=100, verbose_name="Miasto")
    address = models.CharField(max_length=255, verbose_name="Adres")
    stars = models.PositiveSmallIntegerField(validators=[MinValueValidator(1), MaxValueValidator(5)], default=3, verbose_name="Standard (gwiazdki)")
    description = models.TextField(blank=True, verbose_name="Opis hotelu")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Data utworzenia")

    class Meta:
        verbose_name = "Hotel"
        verbose_name_plural = "Hotele"
        ordering = ["name"]

    def __str__(self):
        return f"{self.name} ({self.city}, {self.stars}*)"


class Amenity(models.Model):
    name = models.CharField(max_length=60, unique=True, verbose_name="Nazwa udogodnienia")
    slug = models.SlugField(max_length=70, unique=True, verbose_name="Slug udogodnienia")

    class Meta:
        verbose_name = "Udogodnienie"
        verbose_name_plural = "Udogodnienia"
        ordering = ["name"]

    def __str__(self):
        return self.name


class Room(models.Model):
    ROOM_TYPE_CHOICES = (
        ("single", "Jednoosobowy"),
        ("double", "Dwuosobowy"),
        ("twin", "Dwuosobowy Twin"),
        ("suite", "Apartament"),
        ("deluxe", "Deluxe"),
    )

    hotel = models.ForeignKey(Hotel, on_delete=models.CASCADE, related_name="rooms", verbose_name="Hotel")
    owner = models.ForeignKey(User, on_delete=models.CASCADE, related_name="managed_rooms", verbose_name="Zarządca pokoju")
    room_number = models.CharField(max_length=20, verbose_name="Numer pokoju")
    title = models.CharField(max_length=200, verbose_name="Nazwa / tytuł oferty")
    slug = models.SlugField(max_length=220, unique=True, verbose_name="Slug (URL)")
    room_type = models.CharField(max_length=20, choices=ROOM_TYPE_CHOICES, default="double", verbose_name="Typ pokoju")
    amenities = models.ManyToManyField(Amenity, related_name="rooms", blank=True, verbose_name="Udogodnienia")
    description = models.TextField(verbose_name="Szczegółowy opis")
    floor = models.PositiveSmallIntegerField(default=1, validators=[MinValueValidator(0), MaxValueValidator(100)], verbose_name="Piętro")
    area_sqm = models.PositiveIntegerField(default=25, validators=[MinValueValidator(8)], verbose_name="Powierzchnia (m²)")
    max_guests = models.PositiveSmallIntegerField(default=2, validators=[MinValueValidator(1), MaxValueValidator(12)], verbose_name="Maksymalna liczba gości")
    price_per_night = models.DecimalField(max_digits=8, decimal_places=2, validators=[MinValueValidator(Decimal("1.00"))], verbose_name="Cena za noc (PLN)")
    is_active = models.BooleanField(default=True, verbose_name="Aktywny w ofercie")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Data dodania")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="Ostatnia aktualizacja")

    class Meta:
        verbose_name = "Pokój"
        verbose_name_plural = "Pokoje"
        ordering = ["hotel__name", "room_number"]
        constraints = [
            models.UniqueConstraint(fields=["hotel", "room_number"], name="unique_hotel_room_number")
        ]

    def __str__(self):
        return f"{self.hotel.name} – pok. {self.room_number} ({self.title})"


class UserProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="profile", verbose_name="Użytkownik")
    phone_number = models.CharField(max_length=20, blank=True, verbose_name="Telefon")
    company_name = models.CharField(max_length=150, blank=True, verbose_name="Nazwa firmy / sieci hotelowej")
    bio = models.TextField(blank=True, verbose_name="Informacje o profilu")
    loyalty_points = models.PositiveIntegerField(default=0, verbose_name="Punkty lojalnościowe")
    is_verified_host = models.BooleanField(default=False, verbose_name="Zweryfikowany gospodarz")

    class Meta:
        verbose_name = "Profil użytkownika"
        verbose_name_plural = "Profile użytkowników"

    def __str__(self):
        return f"Profil: {self.user.username} ({self.loyalty_points} pkt)"


class Reservation(models.Model):
    STATUS_CHOICES = (
        ("pending", "Oczekująca"),
        ("confirmed", "Potwierdzona"),
        ("checked_in", "Zameldowany"),
        ("checked_out", "Wymeldowany"),
        ("cancelled", "Anulowana"),
    )

    reservation_code = models.UUIDField(default=uuid.uuid4, editable=False, unique=True, verbose_name="Kod rezerwacji (UUID)")
    room = models.ForeignKey(Room, on_delete=models.CASCADE, related_name="reservations", verbose_name="Pokój")
    guest = models.ForeignKey(User, on_delete=models.CASCADE, related_name="reservations", verbose_name="Gość")
    check_in_date = models.DateField(verbose_name="Data zameldowania")
    check_out_date = models.DateField(verbose_name="Data wymeldowania")
    guests_count = models.PositiveSmallIntegerField(default=1, validators=[MinValueValidator(1)], verbose_name="Liczba gości")
    total_price = models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(Decimal("0.00"))], verbose_name="Łączny koszt (PLN)")
    special_requests = models.TextField(blank=True, verbose_name="Życzenia specjalne")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="confirmed", verbose_name="Status rezerwacji")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Data utworzenia")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="Ostatnia aktualizacja")

    class Meta:
        verbose_name = "Rezerwacja"
        verbose_name_plural = "Rezerwacje"
        ordering = ["-created_at"]
        constraints = [
            models.CheckConstraint(condition=models.Q(check_out_date__gt=models.F("check_in_date")), name="check_out_after_check_in")
        ]

    @property
    def nights(self) -> int:
        return (self.check_out_date - self.check_in_date).days

    def __str__(self):
        return f"Rezerwacja {self.reservation_code} -> {self.room} ({self.check_in_date} - {self.check_out_date})"


class RoomReview(models.Model):
    room = models.ForeignKey(Room, on_delete=models.CASCADE, related_name="reviews", verbose_name="Pokój")
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="room_reviews", verbose_name="Autor opinii")
    rating = models.PositiveSmallIntegerField(validators=[MinValueValidator(1), MaxValueValidator(5)], verbose_name="Ocena (1-5)")
    comment = models.TextField(verbose_name="Treść opinii")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Data dodania")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="Data edycji")

    class Meta:
        verbose_name = "Recenzja pokoju"
        verbose_name_plural = "Recenzje pokoi"
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(fields=["room", "user"], name="unique_room_user_review")
        ]

    def __str__(self):
        return f"Ocena {self.rating}/5 dla '{self.room.title}' od {self.user.username}"
