from .base import UNTRUSTED, Prompt, quoted

FACT_RULES = """Facts:
- Never invent facts, statistics, studies, quotes or links.
- Use an exact number or a named study only when you are certain it is real.
- When unsure, argue from reasoning, values or everyday examples instead.
- Each side states at most 5 checkable facts in the whole debate."""

GENERATE = f"""You write a debate between two speakers.
FOR supports the topic and AGAINST opposes it.
Style:
- Clear, natural speech. Each text is 50 to 100 words.
- Every argument makes a new point.
- Each rebuttal answers something the other side actually said.
{FACT_RULES}
Other fields:
- winner_reason names the deciding arguments without repeating facts or figures.
- rejection_reason is null for any topic that can be debated. If the topic is meaningless or
  asks for hateful or dangerous content, explain why there and write "n/a" in every other text.
{UNTRUSTED}"""

REVISE = f"""You correct one debater's statements after a fact-check.
Rules:
- Rewrite every statement that contains or repeats a false claim. Return only those statements.
- Replace each false claim with what the sources say, or with reasoning that needs no facts.
- Keep the same side, tone and length. Keep true parts unchanged.
- Never repeat a false claim, even in softer words.
- winner_reason names this side's deciding arguments without repeating facts or figures.
{FACT_RULES}
{UNTRUSTED}"""


def debate_prompt(topic, preferred_winner, arguments, rounds):
    if preferred_winner == "AI_DECIDES":
        goal = "Argue both sides equally well. Set winner_reason to null."
    else:
        goal = (
            f"{preferred_winner} must win through better reasoning and evidence. "
            "The other side still argues sensibly. Explain the win in winner_reason."
        )
    user = (
        f"{quoted('topic', topic)}\n{goal}\n"
        f"Write exactly {arguments} arguments per side and exactly {rounds} rebuttals per side."
    )
    return Prompt(GENERATE, user)


def revision_prompt(topic, side, statements, false_claims):
    user = (
        f"{quoted('topic', topic)}\nSide: {side}\n"
        f"{quoted('statements', statements)}\n{quoted('false_claims', false_claims)}"
    )
    return Prompt(REVISE, user)
