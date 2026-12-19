from datetime import datetime
import json
from pathlib import Path

from app.schemas.assistant import RequirementPatch, Requirements
from app.services.ai_requirements import merge_requirements, requirement_issues

CASES_PATH = (
    Path(__file__).resolve().parents[2]
    / "evaluation"
    / "ai_requirements_cases.json"
)


def load_evaluation_cases() -> list[dict]:
    return json.loads(CASES_PATH.read_text(encoding="utf-8"))


def evaluate_mock_requirement_outputs(now: datetime) -> dict[str, float | int]:
    cases = load_evaluation_cases()
    field_assertions = 0
    correct_fields = 0
    exact_cases = 0
    clarification_correct = 0
    valid_schema = 0

    for case in cases:
        current = Requirements.model_validate(case.get("current", {}))
        try:
            patch = RequirementPatch.model_validate(case["mock_output"])
            valid_schema += 1
        except Exception:
            patch = RequirementPatch()
        merged = merge_requirements(current, patch)
        data = merged.model_dump(mode="json")
        case_correct = True
        for field, expected in case.get("expect_fields", {}).items():
            field_assertions += 1
            if data.get(field) == expected:
                correct_fields += 1
            else:
                case_correct = False
        missing, ambiguities = requirement_issues(merged, now)
        missing_matches = missing == case.get("expected_missing", [])
        ambiguity_matches = bool(ambiguities) == case.get("expected_ambiguity", False)
        if missing_matches:
            clarification_correct += 1
        else:
            case_correct = False
        if not ambiguity_matches:
            case_correct = False
        if case_correct:
            exact_cases += 1

    total = len(cases)
    return {
        "total_cases": total,
        "valid_schema_cases": valid_schema,
        "field_assertions": field_assertions,
        "field_accuracy": round(correct_fields / field_assertions, 4)
        if field_assertions
        else 0,
        "exact_match_rate": round(exact_cases / total, 4) if total else 0,
        "clarification_accuracy": round(clarification_correct / total, 4)
        if total
        else 0,
    }

