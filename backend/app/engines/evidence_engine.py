import re

from backend.app.engines.privacy_engine import (
    sanitize_text
)


MIN_SEMANTIC_SCORE = 0.30

STOP_WORDS = {
    "what", "are", "the", "is", "a", "an",
    "of", "in", "on", "and", "or", "for",
    "to", "does", "do", "did", "have",
    "has", "can", "could", "would",
    "should", "this", "that", "it",
    "with", "from", "about", "please",
    "tell", "me", "give", "explain",
    "who", "why", "how", "when", "where"
}


def extract_meaningful_terms(text):

    words = re.findall(
        r"\w+",
        text.lower()
    )

    return {
        word
        for word in words
        if len(word) >= 2
        and word not in STOP_WORDS
    }


def filter_evidence(question, chunks):

    protected_question = sanitize_text(question)

    query_terms = extract_meaningful_terms(
        protected_question
    )

    accepted_chunks = []

    for chunk in chunks:

        content = sanitize_text(
            chunk.get("content", "")
        )

        if not content.strip():
            continue

        content_terms = extract_meaningful_terms(
            content
        )

        overlap = query_terms.intersection(
            content_terms
        )

        semantic_score = chunk.get(
            "semantic_score"
        )

        semantic_match = (
            semantic_score is not None
            and semantic_score >= MIN_SEMANTIC_SCORE
        )

        keyword_match = len(overlap) > 0

        if semantic_match or keyword_match:

            accepted_chunks.append({
                **chunk,
                "matched_terms": sorted(overlap),
                "semantic_match": semantic_match,
                "keyword_match": keyword_match
            })

    return accepted_chunks