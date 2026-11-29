"""Sentence-aware segments using a small, model-free spaCy pipeline."""
from functools import lru_cache
import re


@lru_cache(maxsize=1)
def sentencizer():
    import spacy
    nlp = spacy.blank("xx")
    nlp.max_length = 2_100_000
    nlp.add_pipe("sentencizer")
    return nlp


def split_long_sentence(sentence, maximum):
    words = sentence.split()
    while len(words) > maximum:
        # Prefer a late clause boundary; fall back to whitespace only if necessary.
        choices = [i for i in range(max(1, maximum // 2), maximum + 1)
                   if re.search(r"[,;:—–.!?][\"')\]]?$", words[i - 1])]
        cut = choices[-1] if choices else maximum
        yield " ".join(words[:cut])
        words = words[cut:]
    if words:
        yield " ".join(words)


def split_text(text, target=90):
    if not 40 <= target <= 150:
        raise ValueError("Target segment length must be between 40 and 150 words")
    text = text.strip()
    if not text:
        raise ValueError("Book text is empty")
    maximum = target + 10
    units = [part for sentence in sentencizer()(text).sents
             for part in split_long_sentence(sentence.text.strip(), maximum)]
    chunks, group, count = [], [], 0
    for unit in units:
        size = len(unit.split())
        # Close the group if adding this sentence exceeds max, or moves further
        # from the target once we have a reasonably sized group.
        if group and (count + size > maximum or
                      (count >= target - 10 and abs(count - target) <= abs(count + size - target))):
            chunks.append(" ".join(group))
            group, count = [], 0
        group.append(unit)
        count += size
    if group:
        chunks.append(" ".join(group))
    # This invariant prevents unnoticed losses at sentence or clause boundaries.
    if re.sub(r"\s+", "", " ".join(chunks)) != re.sub(r"\s+", "", text):
        raise ValueError("Sentence segmentation did not preserve the full text")
    return chunks
