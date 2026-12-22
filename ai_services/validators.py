"""The exact JSON shapes we accept from the AI."""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class TopicSuggestions(StrictModel):
    topics: list[Text]


class Argument(StrictModel):
    argument: Text
    supporting_evidence: Text


# "for" is a reserved word in Python, so the field is `for_side` and the JSON key is "for".
class TextPair(StrictModel):
    for_side: Text = Field(alias="for")
    against: Text


class ArgumentPair(StrictModel):
    for_side: Argument = Field(alias="for")
    against: Argument


class DebateDraft(StrictModel):
    rejection_reason: str | None
    openings: TextPair
    arguments: list[ArgumentPair]
    rebuttals: list[TextPair]
    closings: TextPair
    winner_reason: str | None


class RevisedStatement(StrictModel):
    statement_id: int
    content: Text
    supporting_evidence: str | None


class Revision(StrictModel):
    statements: list[RevisedStatement]
    winner_reason: Text


class Verdict(StrictModel):
    reason: Text
    winner: Literal["FOR", "AGAINST"]


class ExtractedClaim(StrictModel):
    sentence_number: int
    claim: Text
    kind: Literal["FACTUAL", "OPINION"]


class ExtractedClaims(StrictModel):
    claims: list[ExtractedClaim]


class SourceStance(StrictModel):
    source_number: int
    stance: Literal["SUPPORTS", "CONTRADICTS", "NEUTRAL"]


class ClaimReview(StrictModel):
    claim_number: int
    stances: list[SourceStance]
    explanation: Text


class EvidenceReview(StrictModel):
    reviews: list[ClaimReview]
