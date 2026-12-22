from .base import UNTRUSTED, Prompt, quoted

SYSTEM = f"""You are a fair debate judge. Decide which side argued better.
Rules:
- Judge logic, relevance, how well each side answered the other, and factual accuracy.
- A CONTRADICTED claim counts strongly against the side that made it.
- Do not use your own opinion of the topic. Speaking order does not matter.
- Give the reason first, in 2 to 4 sentences, then the winner.
{UNTRUSTED}"""


def evaluation_prompt(topic, transcript, fact_check):
    user = (
        f"{quoted('topic', topic)}\n{quoted('transcript', transcript)}\n"
        f"{quoted('fact_check', fact_check)}"
    )
    return Prompt(SYSTEM, user)
