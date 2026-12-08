import os
import sys
import requests

CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
if CURRENT_DIR not in sys.path:
    sys.path.insert(0, CURRENT_DIR)

from telemetry_tracker import TelemetryTracker

API_BASE_URL = os.getenv("API_BASE_URL", "http://127.0.0.1:8000")

SAMPLE_QUERIES = [
    "What are the main concepts covered in this lecture?",
    "Summarize the key advantages and limitations discussed.",
    "What are the main concepts covered in this lecture?",
    "What is the weather forecast for tomorrow?",
]


FIXTURE_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(CURRENT_DIR))),
    "data",
    "raw_lectures",
    "sample_lecture.txt",
)


def ensure_lecture_indexed() -> None:
    """Index the sample lecture first: an empty store makes every query unanswerable."""
    try:
        status = requests.get(f"{API_BASE_URL}/rag/index", timeout=10).json()
    except Exception as exc:
        print(f"Could not read the index status ({exc}); running anyway.\n")
        return

    if status.get("chunks"):
        print(f"Index already holds {status['chunks']} chunk(s).")
        return

    if not os.path.exists(FIXTURE_PATH):
        print(f"No lecture indexed and no fixture at {FIXTURE_PATH}; running anyway.\n")
        return

    with open(FIXTURE_PATH, "rb") as handle:
        response = requests.post(
            f"{API_BASE_URL}/ingestion/upload",
            files={"file": ("sample_lecture.txt", handle, "text/plain")},
            data={"course_id": "NLP_101"},
            timeout=120,
        )
    if response.status_code == 200:
        print(f"Indexed the sample lecture ({response.json().get('indexed_chunks')} chunks).")
    else:
        print(f"Could not index the sample lecture: {response.status_code} {response.text[:200]}")
    print()


def run_benchmark(lecture_id: str = "default") -> None:
    tracker = TelemetryTracker()
    print(f"Running evaluation harness against {API_BASE_URL}...\n")
    ensure_lecture_indexed()

    for idx, query in enumerate(SAMPLE_QUERIES, start=1):
        t0 = tracker.start_timer()
        try:
            resp = requests.post(
                f"{API_BASE_URL}/rag/chat",
                json={"question": query, "lecture_id": lecture_id},
                timeout=120,
            )
            payload = resp.json() if resp.status_code == 200 else {"error": resp.text}
            metric = tracker.record_request(
                start_time=t0,
                query=query,
                response_payload=payload,
                status_code=resp.status_code,
            )
            print(
                f"[{idx}/{len(SAMPLE_QUERIES)}] Route={metric.route} | "
                f"Verified={metric.verified} | Cached={metric.cached} | "
                f"Latency={metric.latency_ms} ms"
            )
        except Exception as exc:
            tracker.record_request(
                start_time=t0,
                query=query,
                response_payload={"route": "error", "verified": False},
                status_code=500,
            )
            print(f"[{idx}/{len(SAMPLE_QUERIES)}] Request failed: {exc}")

    summary = tracker.summarize()
    print("\nEvaluation Summary:")
    for key, val in summary.items():
        print(f"  {key}: {val}")

    report_path = os.path.join(CURRENT_DIR, "benchmark_results", "eval_report.json")
    tracker.export_json(report_path)
    print(f"\nReport saved to: {report_path}")


if __name__ == "__main__":
    run_benchmark()