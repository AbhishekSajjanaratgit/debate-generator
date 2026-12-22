from drf_spectacular.utils import OpenApiExample, extend_schema, extend_schema_view
from rest_framework import status
from rest_framework.generics import ListAPIView, RetrieveDestroyAPIView
from rest_framework.response import Response

from config.schema import errors

from .models import Debate
from .serializers import DebateCreateSerializer, DebateDetailSerializer, DebateSummarySerializer
from .services import queue_debate


class OwnDebatesMixin:
    """Other users' debates are filtered out, so asking for one returns 404."""

    queryset = Debate.objects.select_related("topic")

    def get_queryset(self):
        return super().get_queryset().filter(user_id=self.request.user.pk)


@extend_schema(tags=["Debates"])
class DebateListView(OwnDebatesMixin, ListAPIView):
    serializer_class = DebateSummarySerializer

    def get_throttles(self):
        # Only creating a debate is limited. Reading the history is not.
        self.throttle_scope = "debates" if self.request.method == "POST" else None
        return super().get_throttles()

    def get_queryset(self):
        return super().get_queryset().order_by("-created_at", "-id")

    @extend_schema(
        summary="List your debates",
        responses={200: DebateSummarySerializer(many=True), **errors(401)},
    )
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)

    @extend_schema(
        summary="Generate a debate",
        description=(
            "Queues the debate and returns immediately. "
            "Repeat GET /debates/{id}/ until status is COMPLETED or FAILED."
        ),
        request=DebateCreateSerializer,
        responses={202: DebateSummarySerializer, **errors(400, 401, 409, 429)},
        examples=[
            OpenApiExample(
                "Let the AI judge",
                value={"topic_id": 1, "preferred_winner": "AI_DECIDES", "rounds": 2},
                request_only=True,
            )
        ],
    )
    def post(self, request):
        serializer = DebateCreateSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        debate = queue_debate(request.user, **serializer.validated_data)
        return Response(DebateSummarySerializer(debate).data, status=status.HTTP_202_ACCEPTED)


@extend_schema(tags=["Debates"])
@extend_schema_view(
    get=extend_schema(
        summary="Get a debate", responses={200: DebateDetailSerializer, **errors(401, 404)}
    ),
    delete=extend_schema(summary="Delete a debate", responses={204: None, **errors(401, 404)}),
)
class DebateDetailView(OwnDebatesMixin, RetrieveDestroyAPIView):
    queryset = Debate.objects.select_related("topic").prefetch_related("statements")
    serializer_class = DebateDetailSerializer
