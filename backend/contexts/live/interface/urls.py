from django.urls import path

from . import views as v

urlpatterns = [
    path("live/rooms/", v.RoomListView.as_view(), name="live-rooms"),
    path("live/rooms/<uuid:room_id>/", v.RoomDetailView.as_view(), name="live-room"),
]
