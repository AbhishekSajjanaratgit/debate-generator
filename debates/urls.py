from django.urls import path

from . import views

urlpatterns = [
    path("", views.DebateListView.as_view(), name="debate-list"),
    path("<int:pk>/", views.DebateDetailView.as_view(), name="debate-detail"),
]
