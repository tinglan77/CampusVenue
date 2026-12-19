from datetime import datetime

from app.core.timezone import CAMPUS_TIMEZONE
from app.services.ai_evaluation import (
    evaluate_mock_requirement_outputs,
    load_evaluation_cases,
)


def test_chinese_requirement_evaluation_set_has_at_least_30_cases() -> None:
    cases = load_evaluation_cases()
    assert len(cases) >= 30
    assert len({case["id"] for case in cases}) == len(cases)


def test_mock_structured_output_pipeline_metrics_are_complete() -> None:
    result = evaluate_mock_requirement_outputs(
        datetime(2026, 12, 19, 10, 0, tzinfo=CAMPUS_TIMEZONE)
    )
    assert result["total_cases"] == 36
    assert result["field_accuracy"] == 1.0
    assert result["exact_match_rate"] == 1.0
    assert result["clarification_accuracy"] == 1.0

