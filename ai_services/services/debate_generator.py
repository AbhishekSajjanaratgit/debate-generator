from ai_services.clients.groq_client import generate
from ai_services.prompts.debate_prompts import debate_prompt, revision_prompt
from ai_services.prompts.evaluation_prompts import evaluation_prompt
from ai_services.validators import DebateDraft, Revision, Verdict

ARGUMENTS_PER_SIDE = 3


def generate_debate(topic, preferred_winner, rounds):
    def check(draft):
        if draft.rejection_reason:
            return
        if len(draft.arguments) != ARGUMENTS_PER_SIDE or len(draft.rebuttals) != rounds:
            raise ValueError("Wrong number of arguments or rebuttals")
        if preferred_winner != "AI_DECIDES" and not draft.winner_reason:
            raise ValueError("winner_reason is missing")

    prompt = debate_prompt(topic, preferred_winner, ARGUMENTS_PER_SIDE, rounds)
    return generate(prompt, DebateDraft, max_tokens=5000, check=check)


def revise_statements(topic, side, statements, false_claims, allowed_ids):
    def check(revision):
        ids = [item.statement_id for item in revision.statements]
        if not ids or len(ids) != len(set(ids)) or not set(ids) <= allowed_ids:
            raise ValueError("Revision has missing, repeated or unknown statement ids")

    prompt = revision_prompt(topic, side, statements, false_claims)
    return generate(prompt, Revision, max_tokens=2500, check=check)


def judge_debate(topic, transcript, fact_check):
    return generate(evaluation_prompt(topic, transcript, fact_check), Verdict, max_tokens=1500)
