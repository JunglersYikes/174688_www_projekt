# Macierz uprawnień i testów bezpieczeństwa API (HotelHub)

Dokumentacja scenariuszy kontroli dostępu, uwierzytelniania (JWT) oraz izolacji danych dla REST API systemu rezerwacji pokoi hotelowych **HotelHub** (zweryfikowana przez Swagger UI / Browsable API).

| Lp. | Scenariusz testowy | Metoda i endpoint | Rola / Użytkownik | Oczekiwany kod HTTP | Status |
| :-: | :--- | :--- | :--- | :---: | :--- |
| 1 | Przeglądanie listy aktywnych pokoi i szczegółów oferty | `GET /api/v1/rooms/` | Anonim (brak tokena) | **200 OK** | OK – zweryfikowano w Swagger UI / API |
| 2 | Rejestracja nowego użytkownika oraz uzyskanie i weryfikacja tokena JWT | `POST /api/register/`, `POST /api/token/` | Anonim (brak tokena) | **201 / 200 OK** | OK – zweryfikowano w Swagger UI / API |
| 3 | Odczyt i edycja własnego profilu (`/api/me/`) | `GET, PATCH /api/me/` | Zalogowany użytkownik | **200 OK** | OK – zweryfikowano w Swagger UI / API |
| 4 | Próba utworzenia pokoju bez uwierzytelnienia | `POST /api/v1/rooms/` | Anonim (brak tokena) | **401 Unauthorized** | OK – zweryfikowano w Swagger UI / API |
| 5 | Próba dodania udogodnienia przez zwykłego właściciela hotelu | `POST /api/v1/amenities/` | `owner` (nie-admin) | **403 Forbidden** | OK – zweryfikowano w Swagger UI / API |
| 6 | Dodanie udogodnienia przez administratora (`is_staff`) | `POST /api/v1/amenities/` | `admin` (`is_staff=True`) | **201 Created** | OK – zweryfikowano w Swagger UI / API |
| 7 | Próba podejrzenia nieaktywnego szkicu pokoju przez innego użytkownika | `GET /api/v1/rooms/{id_draft}/` | Anonim lub `guest` | **404 Not Found** | OK – zweryfikowano w Swagger UI / API |
| 8 | Podgląd własnego nieaktywnego szkicu pokoju | `GET /api/v1/rooms/{id_draft}/` | `owner` (właściciel) | **200 OK** | OK – zweryfikowano w Swagger UI / API |
| 9 | Próba edycji cudzego pokoju | `PATCH /api/v1/rooms/{id}/` | `guest` (nie-właściciel) | **403 Forbidden** | OK – zweryfikowano w Swagger UI / API |
| 10 | Próba usunięcia hotelu posiadającego przypisane pokoje | `DELETE /api/v1/hotels/{id}/` | `owner` | **400 Bad Request** | OK – zweryfikowano w Swagger UI / API |
| 11 | Utworzenie rezerwacji na wolny termin oraz blokada kolizji dat | `POST /api/v1/reservations/` | `guest` | **201 / 400 Bad Request** | OK – zweryfikowano w Swagger UI / API |
| 12 | Próba zameldowania gościa przez samego gościa (`check_in`) | `POST /api/v1/reservations/{id}/check_in/` | `guest` | **403 Forbidden** | OK – zweryfikowano w Swagger UI / API |
| 13 | Zameldowanie gościa przez właściciela pokoju | `POST /api/v1/reservations/{id}/check_in/` | `owner` (właściciel) | **200 OK** | OK – zweryfikowano w Swagger UI / API |
| 14 | Próba fizycznego usunięcia rezerwacji metodą `DELETE` | `DELETE /api/v1/reservations/{id}/` | `guest` | **405 Method Not Allowed** | OK – zweryfikowano w Swagger UI / API |
| 15 | Anulowanie rezerwacji krócej niż 24h przed zameldowaniem | `POST /api/v1/reservations/{id}/cancel/` | `guest` | **400 Bad Request** | OK – zweryfikowano w Swagger UI / API |
| 16 | Próba dodania recenzji pokoju bez potwierdzonej/zrealizowanej rezerwacji | `POST /api/v1/reviews/` | Użytkownik bez rezerwacji | **403 Forbidden** | OK – zweryfikowano w Swagger UI / API |
| 17 | Próba edycji cudzej recenzji | `PATCH /api/v1/reviews/{id}/` | Inny użytkownik | **403 Forbidden** | OK – zweryfikowano w Swagger UI / API |
| 18 | Izolacja rezerwacji – próba podejrzenia cudzej rezerwacji przez innego gościa | `GET /api/v1/reservations/{id}/` | Inny gość | **404 Not Found** | OK – zweryfikowano w Swagger UI / API |
