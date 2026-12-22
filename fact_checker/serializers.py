from rest_framework import serializers

from debates.models import FactCheckStatus, Side

from .models import FactCheck, Source


class SummarySerializer(serializers.Serializer):
    fact_check_status = serializers.ChoiceField(choices=FactCheckStatus.choices)
    total_claims = serializers.IntegerField()
    counts = serializers.DictField(child=serializers.IntegerField())


class ClaimSerializer(serializers.ModelSerializer):
    side = serializers.ChoiceField(choices=Side.choices, source="statement.side")
    source_count = serializers.IntegerField()

    class Meta:
        model = FactCheck
        fields = [
            "id",
            "statement_id",
            "side",
            "claim_text",
            "quote",
            "classification",
            "explanation",
            "source_count",
        ]


class SourceSerializer(serializers.ModelSerializer):
    class Meta:
        model = Source
        fields = [
            "id",
            "title",
            "url",
            "publisher",
            "published_at",
            "snippet",
            "stance",
            "quality_tier",
        ]
