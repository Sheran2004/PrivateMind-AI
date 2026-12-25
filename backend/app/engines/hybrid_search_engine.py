RRF_K = 60


def fuse_rankings(
    keyword_results: list,
    semantic_results: list,
    limit: int = 5
):

    combined = {}

    rankings = [
        ("keyword", keyword_results),
        ("semantic", semantic_results)
    ]

    for method, results in rankings:

        seen = set()

        for rank, result in enumerate(results, start=1):

            chunk_id = result["chunk_id"]

            if chunk_id in seen:
                continue

            seen.add(chunk_id)

            if chunk_id not in combined:

                combined[chunk_id] = {
                    **result,
                    "rrf_score": 0.0,
                    "keyword_rank": None,
                    "semantic_rank": None,
                    "keyword_score": None,
                    "semantic_score": None
                }

            entry = combined[chunk_id]

            entry["rrf_score"] += (
                1.0 / (RRF_K + rank)
            )

            entry[f"{method}_rank"] = rank

            entry[f"{method}_score"] = result.get(
                "score"
            )

    ranked = sorted(
        combined.values(),
        key=lambda item: (
            -item["rrf_score"],
            item["chunk_id"]
        )
    )

    results = []

    for item in ranked[:limit]:

        score = round(item["rrf_score"], 8)

        results.append({
            **item,
            "score": score,
            "rrf_score": score
        })

    return results