from decimal import Decimal

from django.contrib.auth.models import User
from django.utils import timezone
from rest_framework import serializers

from .models import Amenity, Hotel, Reservation, Room, RoomReview, UserProfile

ACTIVE_RESERVATION_STATUSES = ["pending", "confirmed", "checked_in"]


class AmenitySerializer(serializers.ModelSerializer):
    class Meta:
        model = Amenity
        fields = ["id", "name", "slug"]
        read_only_fields = ["id"]


class HotelSerializer(serializers.ModelSerializer):
    owner_username = serializers.ReadOnlyField(source="owner.username")
    rooms_count = serializers.IntegerField(source="rooms.count", read_only=True)

    class Meta:
        model = Hotel
        fields = [
            "id", "name", "slug", "owner", "owner_username",
            "city", "address", "stars", "description", "rooms_count", "created_at",
        ]
        read_only_fields = ["id", "owner", "created_at"]


class RoomListSerializer(serializers.ModelSerializer):
    hotel_name = serializers.ReadOnlyField(source="hotel.name")
    hotel_city = serializers.ReadOnlyField(source="hotel.city")
    owner_username = serializers.ReadOnlyField(source="owner.username")
    amenities_count = serializers.IntegerField(source="amenities.count", read_only=True)
    is_luxury = serializers.SerializerMethodField()
    short_description = serializers.SerializerMethodField()

    class Meta:
        model = Room
        fields = [
            "id", "title", "slug", "room_number", "room_type", "hotel", "hotel_name",
            "hotel_city", "owner_username", "max_guests", "area_sqm", "price_per_night",
            "is_luxury", "short_description", "amenities_count", "is_active",
        ]

    def get_is_luxury(self, obj) -> bool:
        return obj.room_type in ("suite", "deluxe") or obj.price_per_night >= Decimal("400.00")

    def get_short_description(self, obj) -> str:
        text = obj.description.strip()
        return f"{text[:80].rstrip()}..." if len(text) > 80 else text


class RoomModelSerializer(serializers.ModelSerializer):
    hotel_name = serializers.ReadOnlyField(source="hotel.name")
    hotel_city = serializers.ReadOnlyField(source="hotel.city")
    owner_username = serializers.ReadOnlyField(source="owner.username")
    amenities_details = AmenitySerializer(source="amenities", many=True, read_only=True)
    amenity_ids = serializers.PrimaryKeyRelatedField(
        many=True, queryset=Amenity.objects.all(), source="amenities", write_only=True, required=False
    )
    is_luxury = serializers.SerializerMethodField()
    price_per_guest = serializers.SerializerMethodField()

    class Meta:
        model = Room
        fields = [
            "id", "hotel", "hotel_name", "hotel_city", "owner", "owner_username",
            "room_number", "title", "slug", "room_type", "amenities_details", "amenity_ids",
            "description", "floor", "area_sqm", "max_guests", "price_per_night",
            "is_luxury", "price_per_guest", "is_active", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "owner", "created_at", "updated_at"]

    def get_is_luxury(self, obj) -> bool:
        return obj.room_type in ("suite", "deluxe") or obj.price_per_night >= Decimal("400.00")

    def get_price_per_guest(self, obj) -> float:
        return round(float(obj.price_per_night) / obj.max_guests, 2)

    def validate_price_per_night(self, value):
        if value < Decimal("50.00"):
            raise serializers.ValidationError("Cena za noc musi wynosić co najmniej 50.00 PLN.")
        return value

    def validate_area_sqm(self, value):
        if value < 10 or value > 500:
            raise serializers.ValidationError("Powierzchnia pokoju musi mieścić się w przedziale od 10 do 500 m².")
        return value

    def validate_hotel(self, value):
        request = self.context.get("request")
        if request and request.user.is_authenticated and not request.user.is_staff and value.owner != request.user:
            raise serializers.ValidationError("Możesz dodawać lub przenosić pokoje wyłącznie w ramach własnych hoteli.")
        return value

    def validate(self, attrs):
        hotel = attrs.get("hotel", getattr(self.instance, "hotel", None))
        room_number = attrs.get("room_number", getattr(self.instance, "room_number", ""))
        room_type = attrs.get("room_type", getattr(self.instance, "room_type", "double"))
        max_guests = attrs.get("max_guests", getattr(self.instance, "max_guests", 2))
        area_sqm = attrs.get("area_sqm", getattr(self.instance, "area_sqm", 25))
        price_per_night = attrs.get("price_per_night", getattr(self.instance, "price_per_night", Decimal("100.00")))
        is_active = attrs.get("is_active", getattr(self.instance, "is_active", True))
        description = attrs.get("description", getattr(self.instance, "description", ""))

        if hotel is not None and room_number:
            duplicate_qs = Room.objects.filter(hotel=hotel, room_number=room_number)
            if self.instance is not None:
                duplicate_qs = duplicate_qs.exclude(pk=self.instance.pk)
            if duplicate_qs.exists():
                raise serializers.ValidationError({"room_number": "Pokój o tym numerze już istnieje w wybranym hotelu."})

        if room_type == "single" and max_guests > 1:
            raise serializers.ValidationError({"max_guests": "Pokój jednoosobowy (single) może przyjąć maksymalnie 1 gościa."})

        if room_type == "suite":
            errors = {}
            if area_sqm < 35:
                errors["area_sqm"] = "Apartament (suite) musi mieć powierzchnię co najmniej 35 m²."
            if price_per_night < Decimal("300.00"):
                errors["price_per_night"] = "Apartament (suite) musi kosztować co najmniej 300.00 PLN za noc."
            if errors:
                raise serializers.ValidationError(errors)

        if is_active and len(description.strip()) < 20:
            raise serializers.ValidationError({"description": "Aktywna oferta pokoju musi posiadać szczegółowy opis (minimum 20 znaków)."})

        return attrs


class UserProfileSerializer(serializers.ModelSerializer):
    class Meta:
        model = UserProfile
        fields = ["phone_number", "company_name", "bio", "loyalty_points", "is_verified_host"]
        read_only_fields = ["loyalty_points", "is_verified_host"]


class UserRegistrationSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, required=True, style={"input_type": "password"})
    password_confirm = serializers.CharField(write_only=True, required=True, style={"input_type": "password"})
    phone_number = serializers.CharField(write_only=True, required=False, allow_blank=True)
    company_name = serializers.CharField(write_only=True, required=False, allow_blank=True)

    class Meta:
        model = User
        fields = ["id", "username", "email", "first_name", "last_name", "password", "password_confirm", "phone_number", "company_name"]

    def validate_email(self, value):
        if value and User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError("Użytkownik z tym adresem e-mail już istnieje.")
        return value

    def validate(self, attrs):
        if attrs["password"] != attrs["password_confirm"]:
            raise serializers.ValidationError({"password_confirm": "Podane hasła nie są identyczne."})
        return attrs

    def create(self, validated_data):
        validated_data.pop("password_confirm")
        phone_number = validated_data.pop("phone_number", "")
        company_name = validated_data.pop("company_name", "")
        user = User.objects.create_user(
            username=validated_data["username"],
            email=validated_data.get("email", ""),
            password=validated_data["password"],
            first_name=validated_data.get("first_name", ""),
            last_name=validated_data.get("last_name", ""),
        )
        UserProfile.objects.create(user=user, phone_number=phone_number, company_name=company_name)
        return user


class CurrentUserSerializer(serializers.ModelSerializer):
    profile = UserProfileSerializer(required=False)

    class Meta:
        model = User
        fields = ["id", "username", "email", "first_name", "last_name", "date_joined", "profile"]
        read_only_fields = ["id", "username", "date_joined"]

    def update(self, instance, validated_data):
        profile_data = validated_data.pop("profile", None)
        instance.email = validated_data.get("email", instance.email)
        instance.first_name = validated_data.get("first_name", instance.first_name)
        instance.last_name = validated_data.get("last_name", instance.last_name)
        instance.save()

        profile, _ = UserProfile.objects.get_or_create(user=instance)
        if profile_data is not None:
            profile.phone_number = profile_data.get("phone_number", profile.phone_number)
            profile.company_name = profile_data.get("company_name", profile.company_name)
            profile.bio = profile_data.get("bio", profile.bio)
            profile.save()
        return instance


class ReservationSerializer(serializers.ModelSerializer):
    room_title = serializers.ReadOnlyField(source="room.title")
    room_number = serializers.ReadOnlyField(source="room.room_number")
    hotel_name = serializers.ReadOnlyField(source="room.hotel.name")
    guest_username = serializers.ReadOnlyField(source="guest.username")
    nights = serializers.IntegerField(read_only=True)

    class Meta:
        model = Reservation
        fields = [
            "id", "reservation_code", "room", "room_title", "room_number", "hotel_name",
            "guest", "guest_username", "check_in_date", "check_out_date", "nights",
            "guests_count", "total_price", "special_requests", "status", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "reservation_code", "guest", "total_price", "status", "created_at", "updated_at"]

    def validate(self, attrs):
        room = attrs.get("room", getattr(self.instance, "room", None))
        check_in = attrs.get("check_in_date", getattr(self.instance, "check_in_date", None))
        check_out = attrs.get("check_out_date", getattr(self.instance, "check_out_date", None))
        guests_count = attrs.get("guests_count", getattr(self.instance, "guests_count", 1))

        if room is None:
            raise serializers.ValidationError({"room": "Pokój jest wymagany."})
        if not room.is_active:
            raise serializers.ValidationError({"room": "Nie można zarezerwować nieaktywnego pokoju."})
        if check_in is None or check_out is None:
            raise serializers.ValidationError("Daty zameldowania i wymeldowania są wymagane.")
        if (self.instance is None or "check_in_date" in attrs) and check_in < timezone.localdate():
            raise serializers.ValidationError({"check_in_date": "Data zameldowania nie może być z przeszłości."})
        if check_out <= check_in:
            raise serializers.ValidationError({"check_out_date": "Data wymeldowania musi być późniejsza niż data zameldowania."})
        if (check_out - check_in).days > 30:
            raise serializers.ValidationError({"check_out_date": "Maksymalna długość pojedynczej rezerwacji wynosi 30 nocy."})
        if guests_count > room.max_guests:
            raise serializers.ValidationError({"guests_count": f"Liczba gości ({guests_count}) przekracza limit pokoju ({room.max_guests})."})

        overlap_qs = Reservation.objects.filter(
            room=room,
            status__in=ACTIVE_RESERVATION_STATUSES,
            check_in_date__lt=check_out,
            check_out_date__gt=check_in,
        )
        if self.instance is not None:
            overlap_qs = overlap_qs.exclude(pk=self.instance.pk)
        if overlap_qs.exists():
            raise serializers.ValidationError("Wybrany pokój jest już zarezerwowany w tym przedziale dat.")

        return attrs


class RoomReviewSerializer(serializers.ModelSerializer):
    room_title = serializers.ReadOnlyField(source="room.title")
    hotel_name = serializers.ReadOnlyField(source="room.hotel.name")
    user_username = serializers.ReadOnlyField(source="user.username")

    class Meta:
        model = RoomReview
        fields = ["id", "room", "room_title", "hotel_name", "user_username", "rating", "comment", "created_at", "updated_at"]
        read_only_fields = ["id", "created_at", "updated_at"]

    def validate(self, attrs):
        if self.instance is None:
            request = self.context.get("request")
            room = attrs.get("room")
            if request and request.user.is_authenticated and room is not None:
                if RoomReview.objects.filter(room=room, user=request.user).exists():
                    raise serializers.ValidationError("Wystawiłeś już recenzję dla tego pokoju.")
        return attrs
