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


def run_benchmark(lecture_id: str = "default") -> None:
    tracker = TelemetryTracker()
    print(f"Running evaluation harness against {API_BASE_URL}...\n")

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