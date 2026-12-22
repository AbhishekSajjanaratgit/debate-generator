from .base import UNTRUSTED, Prompt, quoted

EXTRACT = f"""You find claims in numbered sentences.
Rules:
- FACTUAL means it could be proved true or false with evidence. List the most important first.
- OPINION means a judgement, value or prediction. List at most 3.
- Rewrite each claim so it makes sense alone, without changing its meaning.
- Give the number of the sentence that contains it.
{UNTRUSTED}"""

COMPARE = f"""You compare claims with excerpts from web sources.
For every source of every claim, choose one stance:
- SUPPORTS: the excerpt clearly says the claim is true.
- CONTRADICTS: the excerpt clearly says the claim is false.
- NEUTRAL: anything else, including unclear, partial or unrelated text.
Use only the excerpts, never your own knowledge. When unsure, choose NEUTRAL.
Explain each claim's evidence in 1 or 2 plain sentences.
{UNTRUSTED}"""


def extraction_prompt(sentences, limit):
    numbered = "\n".join(f"{number}. {text}" for number, text in sentences)
    return Prompt(EXTRACT, f"List at most {limit} FACTUAL claims.\n{quoted('sentences', numbered)}")


def comparison_prompt(claims):
    """`claims` is a list of (claim number, claim text, list of excerpts)."""
    blocks = []
    for number, claim, excerpts in claims:
        lines = [f"Claim {number}: {claim}"]
        lines += [f"Source {i}: {text}" for i, text in enumerate(excerpts, start=1)]
        blocks.append("\n".join(lines))
    return Prompt(COMPARE, quoted("claims", "\n\n".join(blocks)))
