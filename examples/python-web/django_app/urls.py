from django.urls import path

from django_app import views

urlpatterns = [
    path("notes/", views.note_list, name="note-list"),
    path("notes/new/", views.note_create, name="note-create"),
    path("notes/count/", views.note_count, name="note-count"),
    path("notes/<int:pk>/", views.note_detail, name="note-detail"),
]
