from django.urls import path

from . import views

urlpatterns = [
    path(
        "debates/<int:debate_id>/fact-check/",
        views.FactCheckSummaryView.as_view(),
        name="fact-check",
    ),
    path("debates/<int:debate_id>/claims/", views.ClaimListView.as_view(), name="claims"),
    path("claims/<int:claim_id>/sources/", views.SourceListView.as_view(), name="sources"),
]
