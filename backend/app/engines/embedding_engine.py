import math
import httpx

from backend.app.engines.privacy_engine import sanitize_text


OLLAMA_URL = "http://127.0.0.1:11434"
EMBEDDING_MODEL = "all-minilm:22m"
EMBEDDING_DIMENSIONS = 384
BATCH_SIZE = 4


def embed_texts(texts: list[str]) -> list[list[float]]:

    if not texts:
        return []

    protected_texts = []

    for text in texts:

        if not isinstance(text, str) or not text.strip():
            raise ValueError("Embedding input must contain text.")

        protected_texts.append(
            sanitize_text(text)
        )

    embeddings = []

    with httpx.Client(
        timeout=60.0,
        trust_env=False
    ) as client:

        for start in range(0, len(protected_texts), BATCH_SIZE):

            batch = protected_texts[start:start + BATCH_SIZE]

            payload = {
                "model": EMBEDDING_MODEL,
                "input": batch,
                "truncate": False,
                "keep_alive": "0s"
            }

            try:
                response = client.post(
                    f"{OLLAMA_URL}/api/embed",
                    json=payload
                )

                response.raise_for_status()

                data = response.json()

            except (httpx.HTTPError, ValueError):
                raise RuntimeError(
                    "Local embedding generation failed."
                ) from None

            vectors = data.get("embeddings")

            if not isinstance(vectors, list):
                raise RuntimeError("Invalid embedding response.")

            if len(vectors) != len(batch):
                raise RuntimeError("Embedding count mismatch.")

            for vector in vectors:

                if (
                    not isinstance(vector, list)
                    or len(vector) != EMBEDDING_DIMENSIONS
                ):
                    raise RuntimeError("Invalid embedding dimensions.")

                if not all(
                    type(value) in (int, float)
                    and math.isfinite(value)
                    for value in vector
                ):
                    raise RuntimeError("Invalid embedding values.")

                embeddings.append(
                    [float(value) for value in vector]
                )

    return embeddings


def embed_text(text: str) -> list[float]:

    return embed_texts([text])[0]


def cosine_similarity(
    vector_a: list[float],
    vector_b: list[float]
) -> float:

    if not vector_a or len(vector_a) != len(vector_b):
        raise ValueError("Vector dimensions must match.")

    dot_product = sum(
        a * b for a, b in zip(vector_a, vector_b)
    )

    norm_a = math.sqrt(
        sum(a * a for a in vector_a)
    )

    norm_b = math.sqrt(
        sum(b * b for b in vector_b)
    )

    if norm_a == 0 or norm_b == 0:
        raise ValueError("Zero-length vector.")

    similarity = dot_product / (norm_a * norm_b)

    return max(-1.0, min(1.0, similarity))

def embed_document_chunk(text: str) -> list[float]:

    import textwrap

    protected_text = sanitize_text(text)

    segments = textwrap.wrap(
        protected_text,
        width=120,
        break_long_words=True,
        break_on_hyphens=False
    )

    if not segments:
        raise ValueError("Document chunk is empty.")

    vectors = embed_texts(segments)

    averaged_vector = [
        sum(vector[i] for vector in vectors) / len(vectors)
        for i in range(EMBEDDING_DIMENSIONS)
    ]

    norm = math.sqrt(
        sum(value * value for value in averaged_vector)
    )

    if norm == 0:
        raise ValueError("Invalid document embedding.")

    return [
        value / norm for value in averaged_vector
    ]