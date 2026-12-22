from .base import UNTRUSTED, Prompt, quoted

SYSTEM = f"""You suggest debate topics.
Rules:
- Each topic is one clear statement that a person can argue FOR or AGAINST.
- Reasonable people must be able to defend both sides truthfully.
- Make the topics clearly different from each other.
- Do not repeat or reword any topic in the avoid list.
- Keep each topic under 150 characters.
{UNTRUSTED}"""


def topic_prompt(category, count, avoid):
    avoid_list = quoted("avoid", "\n".join(avoid) or "none")
    return Prompt(SYSTEM, f"Suggest {count} topics about {category}.\n{avoid_list}")
