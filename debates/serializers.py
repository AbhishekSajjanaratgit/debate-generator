from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from topics.models import Topic
from topics.serializers import TopicSerializer

from .models import Debate, DebateStatement, PreferredWinner, Side

ERROR_MESSAGES = {
    "topic_rejected": "This topic can't be debated. Try a different one.",
    "winner_not_supportable": (
        "The side you chose can't be supported with truthful claims. "
        "Try the other side, AI_DECIDES or a different topic."
    ),
    "ai_rate_limited": "The AI service limit was reached. Try again later.",
}
DEFAULT_ERROR = "The debate could not be generated. Try again."


class DebateCreateSerializer(serializers.Serializer):
    topic_id = serializers.PrimaryKeyRelatedField(queryset=Topic.objects.none(), source="topic")
    preferred_winner = serializers.ChoiceField(choices=PreferredWinner.choices)
    rounds = serializers.IntegerField(min_value=1, max_value=3, default=2)

    def get_fields(self):
        fields = super().get_fields()
        request = self.context.get("request")
        if request and request.user.is_authenticated:
            # Someone else's topic id looks exactly like one that does not exist.
            fields["topic_id"].queryset = Topic.objects.filter(created_by=request.user)
        return fields


class DebateSummarySerializer(serializers.ModelSerializer):
    topic = TopicSerializer()
    error_message = serializers.SerializerMethodField()

    class Meta:
        model = Debate
        fields = [
            "id",
            "topic",
            "preferred_winner",
            "actual_winner",
            "winner_reason",
            "rounds",
            "status",
            "fact_check_status",
            "error_code",
            "error_message",
            "created_at",
            "completed_at",
        ]

    def get_error_message(self, debate) -> str:
        if not debate.error_code:
            return ""
        return ERROR_MESSAGES.get(debate.error_code, DEFAULT_ERROR)


class StatementSerializer(serializers.ModelSerializer):
    class Meta:
        model = DebateStatement
        fields = ["id", "round", "sequence", "content", "supporting_evidence", "revised"]


class ParticipantSerializer(serializers.Serializer):
    side = serializers.ChoiceField(choices=Side.choices)
    opening_statement = StatementSerializer(allow_null=True)
    arguments = StatementSerializer(many=True)
    rebuttals = StatementSerializer(many=True)
    closing_statement = StatementSerializer(allow_null=True)


class DebateDetailSerializer(DebateSummarySerializer):
    participants = serializers.SerializerMethodField()

    class Meta(DebateSummarySerializer.Meta):
        fields = [*DebateSummarySerializer.Meta.fields, "participants"]

    @extend_schema_field(ParticipantSerializer(many=True))
    def get_participants(self, debate):
        statements = list(debate.statements.all())
        if not statements:
            return []
        return ParticipantSerializer(
            [self._participant(side, statements) for side in Side.values], many=True
        ).data

    def _participant(self, side, statements):
        def of_kind(kind):
            return [s for s in statements if s.side == side and s.kind == kind]

        kinds = DebateStatement.Kind
        return {
            "side": side,
            "opening_statement": next(iter(of_kind(kinds.OPENING)), None),
            "arguments": of_kind(kinds.ARGUMENT),
            "rebuttals": of_kind(kinds.REBUTTAL),
            "closing_statement": next(iter(of_kind(kinds.CLOSING)), None),
        }
