import json
import os
import statistics
import time
from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List


@dataclass
class RequestMetric:
    query: str
    route: str
    latency_ms: float
    verified: Any
    cached: bool
    status_code: int
    sources_count: int


@dataclass
class TelemetryTracker:
    records: List[RequestMetric] = field(default_factory=list)

    def start_timer(self) -> float:
        return time.perf_counter()

    def record_request(
        self,
        start_time: float,
        query: str,
        response_payload: Dict[str, Any],
        status_code: int = 200,
    ) -> RequestMetric:
        elapsed_ms = round((time.perf_counter() - start_time) * 1000.0, 2)
        sources = response_payload.get("sources") or []
        metric = RequestMetric(
            query=query,
            route=str(response_payload.get("route", "unknown")),
            latency_ms=elapsed_ms,
            verified=response_payload.get("verified"),
            cached=bool(response_payload.get("cached", False)),
            status_code=status_code,
            sources_count=len(sources),
        )
        self.records.append(metric)
        return metric

    def summarize(self) -> Dict[str, Any]:
        if not self.records:
            return {"total_requests": 0}

        latencies = [r.latency_ms for r in self.records]
        verified_count = sum(1 for r in self.records if r.verified is True)
        cached_count = sum(1 for r in self.records if r.cached)
        success_count = sum(1 for r in self.records if r.status_code == 200)

        return {
            "total_requests": len(self.records),
            "success_rate": round(success_count / len(self.records), 4),
            "verified_rate": round(verified_count / len(self.records), 4),
            "cache_hit_rate": round(cached_count / len(self.records), 4),
            "avg_latency_ms": round(statistics.mean(latencies), 2),
            "p95_latency_ms": round(
                statistics.quantiles(latencies, n=20)[18] if len(latencies) >= 2 else latencies[0],
                2,
            ),
            "min_latency_ms": min(latencies),
            "max_latency_ms": max(latencies),
        }

    def export_json(self, output_path: str) -> None:
        os.makedirs(os.path.dirname(output_path), exist_ok=True)
        report = {
            "summary": self.summarize(),
            "details": [asdict(r) for r in self.records],
        }
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(report, f, indent=2, ensure_ascii=False)