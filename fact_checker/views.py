from django.db.models import Count
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import OpenApiExample, extend_schema
from rest_framework.response import Response
from rest_framework.views import APIView

from config.schema import errors
from debates.models import Debate

from .models import Classification, FactCheck
from .serializers import ClaimSerializer, SourceSerializer, SummarySerializer


@extend_schema(tags=["Fact-checking"])
class FactCheckSummaryView(APIView):
    @extend_schema(
        summary="Get fact-check results for a debate",
        responses={200: SummarySerializer, **errors(401, 404)},
        examples=[
            OpenApiExample(
                "Completed",
                value={
                    "fact_check_status": "COMPLETED",
                    "total_claims": 5,
                    "counts": {
                        "VERIFIED": 3,
                        "CONTRADICTED": 0,
                        "DISPUTED": 1,
                        "UNVERIFIED": 1,
                        "OPINION": 0,
                    },
                },
                response_only=True,
                status_codes=["200"],
            )
        ],
    )
    def get(self, request, debate_id):
        debate = get_object_or_404(Debate, pk=debate_id, user=request.user)
        rows = (
            FactCheck.objects.filter(statement__debate=debate)
            .values_list("classification")
            .annotate(total=Count("id"))
        )
        counts = dict.fromkeys(Classification.values, 0) | dict(rows)
        data = {
            "fact_check_status": debate.fact_check_status,
            "total_claims": sum(counts.values()),
            "counts": counts,
        }
        return Response(SummarySerializer(data).data)


@extend_schema(tags=["Fact-checking"])
class ClaimListView(APIView):
    @extend_schema(
        summary="List the claims in a debate",
        responses={200: ClaimSerializer(many=True), **errors(401, 404)},
    )
    def get(self, request, debate_id):
        debate = get_object_or_404(Debate, pk=debate_id, user=request.user)
        claims = (
            FactCheck.objects.filter(statement__debate=debate)
            .select_related("statement")
            .annotate(source_count=Count("sources"))
            .order_by("statement__sequence", "id")
        )
        return Response(ClaimSerializer(claims, many=True).data)


@extend_schema(tags=["Fact-checking"])
class SourceListView(APIView):
    @extend_schema(
        summary="List the sources for a claim",
        responses={200: SourceSerializer(many=True), **errors(401, 404)},
    )
    def get(self, request, claim_id):
        claim = get_object_or_404(FactCheck, pk=claim_id, statement__debate__user=request.user)
        sources = claim.sources.order_by("quality_tier", "id")
        return Response(SourceSerializer(sources, many=True).data)
