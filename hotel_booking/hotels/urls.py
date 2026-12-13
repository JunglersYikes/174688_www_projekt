from django.contrib.auth import views as auth_views
from django.urls import path

from . import views

app_name = "hotels"

urlpatterns = [
    path("", views.room_list, name="room-list"),
    path("login/", auth_views.LoginView.as_view(template_name="hotels/login.html"), name="login"),
    path("logout/", auth_views.LogoutView.as_view(next_page="hotels:room-list"), name="logout"),
    path("register/", views.register_view, name="register"),
    path("my-reservations/", views.my_reservations, name="my-reservations"),
    path("my-reservations/<int:pk>/cancel/", views.cancel_reservation_view, name="cancel-reservation"),
    path("rooms/<slug:slug>/", views.room_detail, name="room-detail"),
    path("rooms/<slug:slug>/book/", views.book_room_view, name="book-room"),
    path("rooms/<slug:slug>/review/", views.add_review_view, name="add-review"),
    path("hotels/<slug:hotel_slug>/", views.rooms_by_hotel, name="rooms-by-hotel"),
]
