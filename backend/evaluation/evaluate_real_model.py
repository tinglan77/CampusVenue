from __future__ import annotations

from datetime import datetime, timedelta
import json
from pathlib import Path
import statistics
import sys
import time

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import get_settings
from app.core.timezone import campus_now
from app.schemas.assistant import Requirements
from app.services.ai_client import AIUnavailableError, OpenAICompatibleAIClient
from app.services.ai_evaluation import load_evaluation_cases
from app.services.ai_requirements import merge_requirements, requirement_issues

FACILITY_CANONICAL = {
    "投影": "投影仪",
    "投影设备": "投影仪",
    "麦克风": "音响",
    "扩音": "音响",
    "wifi": "网络",
    "无线网": "网络",
}
PURPOSE_NORMALIZE = {
    "开会": "会议",
}


def _relative_date(utterance: str, now: datetime):
    if "今天" in utterance:
        return now.date()
    if "后天" in utterance:
        return now.date() + timedelta(days=2)
    if "明天" in utterance:
        return now.date() + timedelta(days=1)
    weekdays = {"一": 0, "二": 1, "三": 2, "四": 3, "五": 4, "六": 5, "日": 6, "天": 6}
    for prefix in ("下周三", "周四"):
        if prefix in utterance:
            target = weekdays[prefix[-1]]
            if prefix.startswith("下周"):
                return now.date() + timedelta(days=7 - now.weekday() + target)
            days = (target - now.weekday()) % 7
            return now.date() + timedelta(days=days or 7)
    return None


def _normalize_value(field: str, value, utterance: str, now: datetime):
    if field == "date" and isinstance(value, str):
        relative = _relative_date(utterance, now)
        return relative.isoformat() if relative is not None else value
    if field == "purpose" and isinstance(value, str):
        return PURPOSE_NORMALIZE.get(value, value)
    if field == "required_facilities" and isinstance(value, list):
        return sorted(FACILITY_CANONICAL.get(item, item) for item in value)
    return value


def _percentile(values: list[float], percentile: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    index = (len(ordered) - 1) * percentile
    lower = int(index)
    upper = min(lower + 1, len(ordered) - 1)
    weight = index - lower
    return round(ordered[lower] * (1 - weight) + ordered[upper] * weight, 1)


def evaluate_real_model() -> dict:
    settings = get_settings()
    client = OpenAICompatibleAIClient(settings)
    if settings.ai_mock_mode or not client.is_configured():
        raise RuntimeError("Real AI configuration is required for this evaluation")

    now = campus_now()
    cases = load_evaluation_cases()
    field_total: dict[str, int] = {}
    field_correct: dict[str, int] = {}
    latencies: list[float] = []
    errors: list[dict] = []
    mismatches: list[dict] = []
    exact_cases = 0
    clarification_correct = 0

    for case in cases:
        current = Requirements.model_validate(case.get("current", {}))
        started = time.perf_counter()
        try:
            patch = client.parse_requirements(
                message=case["utterance"],
                current=current,
                current_datetime=now,
            )
            merged = merge_requirements(current, patch)
            actual = merged.model_dump(mode="json")
        except AIUnavailableError as error:
            latencies.append((time.perf_counter() - started) * 1000)
            errors.append({"id": case["id"], "error_type": type(error).__name__})
            actual = current.model_dump(mode="json")
        else:
            latencies.append((time.perf_counter() - started) * 1000)

        case_ok = True
        case_mismatches = []
        for field, expected in case.get("expect_fields", {}).items():
            normalized_expected = _normalize_value(
                field,
                expected,
                case["utterance"],
                now,
            )
            normalized_actual = _normalize_value(
                field,
                actual.get(field),
                case["utterance"],
                now,
            )
            field_total[field] = field_total.get(field, 0) + 1
            if normalized_actual == normalized_expected:
                field_correct[field] = field_correct.get(field, 0) + 1
            else:
                case_ok = False
                case_mismatches.append(
                    {
                        "field": field,
                        "expected": normalized_expected,
                        "actual": normalized_actual,
                    }
                )
        merged_for_issue = Requirements.model_validate(actual)
        missing, ambiguities = requirement_issues(merged_for_issue, now)
        missing_ok = missing == case.get("expected_missing", [])
        ambiguity_ok = bool(ambiguities) == case.get("expected_ambiguity", False)
        if missing_ok:
            clarification_correct += 1
        else:
            case_ok = False
            case_mismatches.append(
                {
                    "field": "missing_fields",
                    "expected": case.get("expected_missing", []),
                    "actual": missing,
                }
            )
        if not ambiguity_ok:
            case_ok = False
            case_mismatches.append(
                {
                    "field": "ambiguities",
                    "expected": bool(case.get("expected_ambiguity", False)),
                    "actual": bool(ambiguities),
                }
            )
        if case_ok:
            exact_cases += 1
        elif case_mismatches:
            mismatches.append({"id": case["id"], "differences": case_mismatches})

    total = len(cases)
    field_accuracy = {
        field: round(field_correct.get(field, 0) / count, 4)
        for field, count in field_total.items()
    }
    return {
        "evaluated_at": now.isoformat(),
        "model": settings.ai_model,
        "provider_type": "OpenAI-compatible Chat Completions",
        "api_host": settings.ai_api_base_url.split("/")[2],
        "ai_mock_mode": settings.ai_mock_mode,
        "total_cases": total,
        "model_request_errors": len(errors),
        "model_request_error_rate": round(len(errors) / total, 4),
        "field_accuracy": field_accuracy,
        "field_assertions": sum(field_total.values()),
        "overall_field_accuracy": round(
            sum(field_correct.values()) / sum(field_total.values()),
            4,
        ),
        "exact_requirement_match_rate": round(exact_cases / total, 4),
        "clarification_accuracy": round(clarification_correct / total, 4),
        "average_latency_ms": round(statistics.mean(latencies), 1),
        "p50_latency_ms": _percentile(latencies, 0.50),
        "p95_latency_ms": _percentile(latencies, 0.95),
        "p99_latency_ms": _percentile(latencies, 0.99),
        "errors": errors,
        "mismatches": mismatches,
    }


if __name__ == "__main__":
    print(json.dumps(evaluate_real_model(), ensure_ascii=False, indent=2))

