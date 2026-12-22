from django.urls import path

from . import views

urlpatterns = [
    path("", views.CustomTopicView.as_view(), name="topic-create"),
    path("categories/", views.CategoryListView.as_view(), name="topic-categories"),
    path("suggestions/", views.SuggestionView.as_view(), name="topic-suggestions"),
]
