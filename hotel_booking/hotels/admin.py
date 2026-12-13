from django.contrib import admin
from .models import Amenity, Hotel, Reservation, Room, RoomReview, UserProfile


@admin.register(Hotel)
class HotelAdmin(admin.ModelAdmin):
    list_display = ("name", "city", "stars", "owner", "rooms_count", "created_at")
    list_filter = ("city", "stars")
    search_fields = ("name", "city", "address", "description")
    prepopulated_fields = {"slug": ("name",)}
    ordering = ("name",)

    @admin.display(description="Liczba pokoi")
    def rooms_count(self, obj):
        return obj.rooms.count()


@admin.register(Amenity)
class AmenityAdmin(admin.ModelAdmin):
    list_display = ("name", "slug")
    search_fields = ("name",)
    prepopulated_fields = {"slug": ("name",)}


@admin.register(Room)
class RoomAdmin(admin.ModelAdmin):
    list_display = ("title", "hotel", "room_number", "room_type", "max_guests", "price_per_night", "is_active")
    list_filter = ("hotel", "room_type", "is_active", "amenities")
    search_fields = ("title", "room_number", "description", "hotel__name", "hotel__city")
    prepopulated_fields = {"slug": ("title",)}
    list_editable = ("is_active", "price_per_night")
    filter_horizontal = ("amenities",)
    ordering = ("hotel__name", "room_number")

    fieldsets = (
        ("Podstawowe informacje", {"fields": ("hotel", "owner", "room_number", "title", "slug", "room_type", "amenities", "description")}),
        ("Parametry i oferta", {"fields": ("floor", "area_sqm", "max_guests", "price_per_night", "is_active")}),
    )


@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):
    list_display = ("user", "company_name", "phone_number", "loyalty_points", "is_verified_host")
    list_filter = ("is_verified_host",)
    search_fields = ("user__username", "user__email", "company_name", "phone_number")


@admin.register(Reservation)
class ReservationAdmin(admin.ModelAdmin):
    list_display = ("reservation_code", "room", "guest", "check_in_date", "check_out_date", "guests_count", "total_price", "status")
    list_filter = ("status", "check_in_date", "room__hotel")
    search_fields = ("reservation_code", "room__title", "guest__username", "room__hotel__name")
    readonly_fields = ("reservation_code", "created_at", "updated_at")
    date_hierarchy = "check_in_date"
    ordering = ("-created_at",)


@admin.register(RoomReview)
class RoomReviewAdmin(admin.ModelAdmin):
    list_display = ("room", "user", "rating", "created_at")
    list_filter = ("rating", "created_at")
    search_fields = ("room__title", "user__username", "comment")
    readonly_fields = ("created_at", "updated_at")
