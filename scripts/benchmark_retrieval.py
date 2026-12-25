import csv
import time
import statistics
from pathlib import Path
from getpass import getpass

import httpx


BASE_URL = "http://127.0.0.1:8001"

METHODS = {
    "BM25": "/api/v1/documents/search",
    "Semantic": "/api/v1/documents/semantic-search",
    "Hybrid RRF": "/api/v1/documents/hybrid-search"
}

TEST_CASES = [
    {
        "id": "Q1",
        "query": "Project Aurora",
        "expected": "PrivateMind_Test.txt"
    },
    {
        "id": "Q2",
        "query": "What technologies does Project Aurora use?",
        "expected": "PrivateMind_Test.txt"
    },
    {
        "id": "Q3",
        "query": "What are the technical skills of the candidate?",
        "expected": "Final_Resume.pdf"
    }
]

REPETITIONS = 2


def run_benchmark(client):

    records = []

    for repetition in range(1, REPETITIONS + 1):

        for case in TEST_CASES:

            for method, endpoint in METHODS.items():

                started = time.perf_counter()

                response = client.post(
                    endpoint,
                    json={
                        "query": case["query"],
                        "document_id": None,
                        "limit": 5
                    }
                )

                latency = round(
                    (time.perf_counter() - started) * 1000,
                    2
                )

                response.raise_for_status()

                data = response.json()
                results = data.get("results", [])

                filenames = [
                    item["filename"]
                    for item in results
                ]

                try:
                    rank = (
                        filenames.index(case["expected"]) + 1
                    )
                except ValueError:
                    rank = None

                record = {
                    "query_id": case["id"],
                    "method": method,
                    "repetition": repetition,
                    "latency_ms": latency,
                    "result_count": len(results),
                    "expected_rank": rank,
                    "hit_at_1": int(rank == 1),
                    "hit_at_3": int(
                        rank is not None and rank <= 3
                    ),
                    "reciprocal_rank": (
                        round(1 / rank, 6)
                        if rank else 0
                    ),
                    "semantic_status": data.get(
                        "semantic_status",
                        ""
                    )
                }

                records.append(record)

                print(
                    f"{case['id']} | "
                    f"{method:12} | "
                    f"{latency:8.2f} ms | "
                    f"Rank: {rank}"
                )

    return records


def print_summary(records):

    print("\n========== RETRIEVAL BENCHMARK ==========")

    for method in METHODS:

        runs = [
            row for row in records
            if row["method"] == method
        ]

        latency = [
            row["latency_ms"] for row in runs
        ]

        print(f"\n{method}")

        print("Requests:", len(runs))

        print(
            "Average latency:",
            round(statistics.mean(latency), 2),
            "ms"
        )

        print(
            "Median latency:",
            round(statistics.median(latency), 2),
            "ms"
        )

        print(
            "Hit@1:",
            round(
                statistics.mean(
                    row["hit_at_1"] for row in runs
                ) * 100,
                2
            ),
            "%"
        )

        print(
            "Hit@3:",
            round(
                statistics.mean(
                    row["hit_at_3"] for row in runs
                ) * 100,
                2
            ),
            "%"
        )

        print(
            "MRR:",
            round(
                statistics.mean(
                    row["reciprocal_rank"] for row in runs
                ),
                4
            )
        )

    print("\n========================================")


def save_csv(records):

    output = Path("benchmarks")
    output.mkdir(exist_ok=True)

    path = output / "retrieval_benchmark.csv"

    with path.open(
        "w",
        newline="",
        encoding="utf-8"
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=records[0].keys()
        )

        writer.writeheader()
        writer.writerows(records)

    print("\nResults saved:", path)


def main():

    with httpx.Client(
        base_url=BASE_URL,
        timeout=120.0,
        trust_env=False
    ) as client:

        status = client.get("/api/v1/vault/status")
        status.raise_for_status()

        if status.json().get("unlocked"):

            print(
                "Lock the Secure Vault in the browser "
                "before running this benchmark."
            )

            return

        password = getpass("Enter Master Password: ")

        try:

            response = client.post(
                "/api/v1/vault/unlock",
                json={"password": password}
            )

        finally:

            del password

        response.raise_for_status()

        client.headers["X-Vault-Token"] = (
            response.json()["token"]
        )

        try:

            print("\nStarting retrieval benchmark...\n")

            records = run_benchmark(client)

            print_summary(records)
            save_csv(records)

        finally:

            response = client.post(
                "/api/v1/vault/lock"
            )

            response.raise_for_status()

            client.headers.pop(
                "X-Vault-Token",
                None
            )

            print("\nSecure Vault locked.")


if __name__ == "__main__":
    main()