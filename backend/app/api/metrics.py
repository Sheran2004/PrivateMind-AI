import csv
import io

from fastapi import APIRouter, Query
from fastapi.responses import Response

from backend.app.database.db import get_connection


router = APIRouter(
    prefix="/api/v1/metrics",
    tags=["Performance Metrics"]
)


@router.get("/runs")
def get_runs(
    limit: int = Query(100, ge=1, le=500)
):

    conn = get_connection()

    try:
        rows = conn.execute("""
            SELECT *
            FROM inference_runs
            ORDER BY id DESC
            LIMIT ?
        """, (limit,)).fetchall()

        return [dict(row) for row in rows]

    finally:
        conn.close()


@router.get("/summary")
def get_summary():

    conn = get_connection()

    try:
        row = conn.execute("""
            SELECT
                COUNT(*) AS total_runs,

                SUM(
                    CASE WHEN status = 'success'
                    THEN 1 ELSE 0 END
                ) AS successful_runs,

                SUM(
                    CASE WHEN status = 'failed'
                    THEN 1 ELSE 0 END
                ) AS failed_runs,

                SUM(
                    CASE WHEN status = 'paused'
                    THEN 1 ELSE 0 END
                ) AS paused_runs,

                AVG(
                    CASE WHEN status = 'success'
                    THEN duration_seconds END
                ) AS average_duration,

                AVG(
                    CASE WHEN status = 'success'
                    THEN tokens_per_second END
                ) AS average_tokens_per_second

            FROM inference_runs
        """).fetchone()

        return dict(row)

    finally:
        conn.close()


@router.get("/export")
def export_metrics():

    conn = get_connection()

    try:
        cursor = conn.execute("""
            SELECT *
            FROM inference_runs
            ORDER BY id DESC
        """)

        columns = [
            column[0]
            for column in cursor.description
        ]

        rows = cursor.fetchall()

    finally:
        conn.close()

    output = io.StringIO()

    writer = csv.writer(output)

    writer.writerow(columns)

    for row in rows:
        writer.writerow(list(row))

    return Response(
        content=output.getvalue(),
        media_type="text/csv",
        headers={
            "Content-Disposition":
                "attachment; filename=privatemind_benchmarks.csv"
        }
    )