import re

BREAK = re.compile(r"(?<=[.!?])\s+")
# A full stop after these does not end a sentence.
ABBREVIATION = re.compile(r"\b(Dr|Mr|Mrs|Ms|Prof|St|vs|No|approx|e\.g|i\.e|U\.S|U\.K|U\.N)\.$")


def split_sentences(text):
    sentences = []
    for piece in BREAK.split(text.strip()):
        if sentences and ABBREVIATION.search(sentences[-1]):
            sentences[-1] += f" {piece}"
        elif piece:
            sentences.append(piece)
    return sentences


def remove_sentences(text, unwanted):
    """Return the text without the unwanted sentences. Unchanged text keeps its spacing."""
    sentences = split_sentences(text)
    kept = [sentence for sentence in sentences if sentence not in unwanted]
    return text if len(kept) == len(sentences) else " ".join(kept)
