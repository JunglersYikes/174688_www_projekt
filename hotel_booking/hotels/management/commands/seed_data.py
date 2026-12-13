from datetime import timedelta
from decimal import Decimal

from django.contrib.auth.models import User
from django.core.management.base import BaseCommand
from django.utils import timezone

from hotels.models import Amenity, Hotel, Reservation, Room, RoomReview, UserProfile


def _get_or_create_user(username, email, password, first_name, last_name, is_staff=False, **profile_defaults):
    user, created = User.objects.get_or_create(
        username=username,
        defaults={
            "email": email,
            "first_name": first_name,
            "last_name": last_name,
            "is_staff": is_staff,
            "is_superuser": is_staff,
        },
    )
    if created:
        user.set_password(password)
        user.save()
    UserProfile.objects.get_or_create(user=user, defaults=profile_defaults)
    return user


class Command(BaseCommand):
    help = "Wypełnia bazę danych przykładowymi danymi systemu HotelHub."

    def handle(self, *args, **options):
        _get_or_create_user("admin", "admin@hotelhub.local", "admin", "Administrator", "Systemu", True, company_name="HotelHub HQ", is_verified_host=True)
        owner = _get_or_create_user("owner", "owner@hotelhub.local", "owner", "Adam", "Kowalski", phone_number="+48 500 100 200", company_name="Baltic & Tatra Hotels Sp. z o.o.", bio="Operator hoteli miejskich i górskich.", is_verified_host=True)
        guest = _get_or_create_user("guest", "guest@hotelhub.local", "guest", "Ewa", "Nowak", phone_number="+48 600 300 400", bio="Podróżniczka służbowa.", loyalty_points=120)

        hotels = {}
        for name, slug, city, address, stars, desc in [
            ("Grand Hotel Warmia", "grand-hotel-warmia", "Olsztyn", "ul. Jeziorna 12", 4, "Elegancki hotel z widokiem na jezioro Ukiel i strefą SPA."),
            ("Boutique Aparthotel Kraków", "boutique-aparthotel-krakow", "Kraków", "ul. Floriańska 44", 5, "Kameralny obiekt klasy premium w sercu Starego Miasta."),
            ("Tatry View Resort", "tatry-view-resort", "Zakopane", "ul. Krupówki 88", 4, "Górski resort z panoramicznym widokiem na Giewont."),
        ]:
            hotels[slug], _ = Hotel.objects.get_or_create(slug=slug, defaults={"name": name, "owner": owner, "city": city, "address": address, "stars": stars, "description": desc})

        amenities = {}
        for name, slug in [
            ("Wi-Fi", "wifi"), ("Klimatyzacja", "klimatyzacja"), ("Balkon", "balkon"),
            ("Śniadanie w cenie", "sniadanie-w-cenie"), ("Dostęp do SPA", "dostep-do-spa"), ("Parking podziemny", "parking-podziemny"),
        ]:
            amenities[slug], _ = Amenity.objects.get_or_create(slug=slug, defaults={"name": name})

        rooms_spec = [
            ("grand-hotel-warmia", "101", "Przytulny pokój jednoosobowy z widokiem na park", "warmia-101-single", "single", "Cichy pokój jednoosobowy idealny na wyjazd biznesowy przy lesie miejskim.", 1, 18, 1, "210.00", True, ["wifi", "sniadanie-w-cenie"]),
            ("grand-hotel-warmia", "204", "Pokój dwuosobowy Deluxe z tarasem nad jeziorem", "warmia-204-deluxe", "deluxe", "Przestronny pokój Deluxe z tarasem i bezpośrednim dostępem do strefy SPA.", 2, 34, 2, "420.00", True, ["wifi", "klimatyzacja", "balkon", "dostep-do-spa"]),
            ("boutique-aparthotel-krakow", "301", "Apartament Królewski na Starym Mieście", "krakow-301-suite", "suite", "Dwupokojowy apartament o podwyższonym standardzie z widokiem na Stare Miasto.", 3, 58, 4, "680.00", True, ["wifi", "klimatyzacja", "sniadanie-w-cenie", "parking-podziemny"]),
            ("boutique-aparthotel-krakow", "105", "Komfortowy pokój Twin dla podróżujących w duecie", "krakow-105-twin", "twin", "Nowoczesny pokój z dwoma łóżkami, biurkiem i szybkim łączem światłowodowym.", 1, 26, 2, "320.00", True, ["wifi", "klimatyzacja", "sniadanie-w-cenie"]),
            ("tatry-view-resort", "402", "Górski pokój rodzinny z balkonem na Giewont", "tatry-402-double", "double", "Jasny pokój w stylu zakopiańskim z dużym balkonem wychodzącym na Tatry.", 4, 30, 3, "360.00", True, ["wifi", "balkon", "dostep-do-spa", "parking-podziemny"]),
            ("tatry-view-resort", "501", "Apartament Panorama w przygotowaniu (szkic)", "tatry-501-draft", "suite", "Nowy apartament na ostatnim piętrze w trakcie aranżacji przed sezonem zimowym.", 5, 65, 4, "790.00", False, ["wifi", "balkon", "dostep-do-spa"]),
        ]
        rooms = {}
        for h_slug, num, title, slug, r_type, desc, floor, area, guests, price, active, am_slugs in rooms_spec:
            room, _ = Room.objects.get_or_create(
                slug=slug,
                defaults={
                    "hotel": hotels[h_slug], "owner": owner, "room_number": num, "title": title,
                    "room_type": r_type, "description": desc, "floor": floor, "area_sqm": area,
                    "max_guests": guests, "price_per_night": Decimal(price), "is_active": active,
                },
            )
            room.amenities.set([amenities[s] for s in am_slugs])
            rooms[slug] = room

        today = timezone.localdate()
        for r_slug, delta_in, delta_out, req, st in [
            ("warmia-204-deluxe", -10, -7, "Późniejsze wymeldowanie w niedzielę.", "checked_out"),
            ("krakow-301-suite", 10, 13, "Pokój z daleka od windy.", "confirmed"),
        ]:
            target_room = rooms[r_slug]
            c_in, c_out = today + timedelta(days=delta_in), today + timedelta(days=delta_out)
            if not Reservation.objects.filter(room=target_room, guest=guest, check_in_date=c_in).exists():
                Reservation.objects.create(
                    room=target_room, guest=guest, check_in_date=c_in, check_out_date=c_out,
                    guests_count=2, total_price=target_room.price_per_night * 3, special_requests=req, status=st,
                )

        RoomReview.objects.get_or_create(
            room=rooms["warmia-204-deluxe"],
            user=guest,
            defaults={"rating": 5, "comment": "Wspaniały widok na jezioro, bardzo czysto i świetna strefa SPA."},
        )
        self.stdout.write(self.style.SUCCESS("Zasiano dane demo HotelHub."))
