from datetime import datetime, timedelta

from app.core.timezone import CAMPUS_TIMEZONE
from app.schemas.assistant import RequirementPatch, Requirements


def merge_requirements(
    current: Requirements | None,
    patch: RequirementPatch,
) -> Requirements:
    base = (current or Requirements()).model_dump()
    fields = patch.model_fields_set
    for field in (
        "date",
        "start_time",
        "end_time",
        "duration_minutes",
        "people_count",
        "category_name",
        "purpose",
    ):
        if field in fields and getattr(patch, field) is not None:
            base[field] = getattr(patch, field)
    if patch.clear_category:
        base["category_name"] = None
    if patch.clear_facilities:
        base["required_facilities"] = []
    elif "required_facilities" in fields and patch.required_facilities is not None:
        base["required_facilities"] = patch.required_facilities

    requirements = Requirements.model_validate(base)
    if (
        requirements.start_time is not None
        and requirements.end_time is None
        and requirements.duration_minutes is not None
    ):
        anchor = datetime.combine(
            requirements.date or datetime.now(CAMPUS_TIMEZONE).date(),
            requirements.start_time,
        )
        end = anchor + timedelta(minutes=requirements.duration_minutes)
        if end.date() == anchor.date():
            requirements.end_time = end.time().replace(second=0, microsecond=0)
    if requirements.start_time is not None and requirements.end_time is not None:
        start_minutes = requirements.start_time.hour * 60 + requirements.start_time.minute
        end_minutes = requirements.end_time.hour * 60 + requirements.end_time.minute
        if end_minutes > start_minutes:
            requirements.duration_minutes = end_minutes - start_minutes
    return requirements


def requirement_issues(
    requirements: Requirements,
    now: datetime,
) -> tuple[list[str], list[str]]:
    missing: list[str] = []
    ambiguities: list[str] = []
    if requirements.date is None:
        missing.append("date")
    elif requirements.date < now.date():
        ambiguities.append("预约日期不能早于今天")
    if requirements.start_time is None:
        missing.append("start_time")
    if requirements.end_time is None:
        missing.append("end_time")
    if requirements.people_count is None:
        missing.append("people_count")
    if not requirements.purpose:
        missing.append("purpose")
    if (
        requirements.start_time is not None
        and requirements.end_time is not None
        and requirements.start_time >= requirements.end_time
    ):
        ambiguities.append("结束时间必须晚于开始时间")
    if (
        requirements.date == now.date()
        and requirements.start_time is not None
        and requirements.start_time <= now.timetz().replace(tzinfo=None)
    ):
        ambiguities.append("今天的预约开始时间必须晚于当前时间")
    return missing, ambiguities


def clarification_text(missing: list[str], ambiguities: list[str]) -> str:
    labels = {
        "date": "具体日期",
        "start_time": "开始时间",
        "end_time": "结束时间或持续时间",
        "people_count": "使用人数",
        "purpose": "使用目的",
    }
    parts = [labels[field] for field in missing]
    questions = []
    if parts:
        questions.append(f"还需要确认：{'、'.join(parts)}。")
    if ambiguities:
        questions.extend(f"{item}，请修改后重试。" for item in ambiguities)
    return "".join(questions) or "请补充预约条件。"

