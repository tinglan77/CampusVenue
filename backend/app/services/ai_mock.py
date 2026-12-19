from __future__ import annotations

from datetime import datetime, timedelta
import re

from app.core.timezone import CAMPUS_TIMEZONE
from app.schemas.assistant import RequirementPatch, Requirements

CHINESE_NUMBERS = {
    "零": 0,
    "一": 1,
    "二": 2,
    "两": 2,
    "三": 3,
    "四": 4,
    "五": 5,
    "六": 6,
    "七": 7,
    "八": 8,
    "九": 9,
    "十": 10,
}

WEEKDAYS = {"一": 0, "二": 1, "三": 2, "四": 3, "五": 4, "六": 5, "日": 6, "天": 6}
CATEGORY_TERMS = ("教室", "会议室", "体育场地", "实验室", "活动空间")
FACILITY_ALIASES = {
    "投影仪": ("投影仪", "投影设备", "投影"),
    "白板": ("白板",),
    "空调": ("空调",),
    "音响": ("音响", "麦克风", "扩音"),
    "网络": ("网络", "wifi", "WiFi", "无线网"),
    "篮球架": ("篮球架",),
}


def _number(value: str) -> int | None:
    if value.isdigit():
        return int(value)
    if value in CHINESE_NUMBERS:
        return CHINESE_NUMBERS[value]
    if len(value) == 2 and value[0] == "十" and value[1] in CHINESE_NUMBERS:
        return 10 + CHINESE_NUMBERS[value[1]]
    return None


def _parse_date(text: str, now: datetime):
    if match := re.search(r"(20\d{2})[-/.年](\d{1,2})[-/.月](\d{1,2})日?", text):
        return now.date().replace(
            year=int(match.group(1)),
            month=int(match.group(2)),
            day=int(match.group(3)),
        )
    if "后天" in text:
        return now.date() + timedelta(days=2)
    if "明天" in text:
        return now.date() + timedelta(days=1)
    if "今天" in text:
        return now.date()
    if match := re.search(r"下(?:周|星期)([一二三四五六日天])", text):
        target = WEEKDAYS[match.group(1)]
        days = 7 - now.weekday() + target
        return now.date() + timedelta(days=days)
    if match := re.search(r"(?:周|星期)([一二三四五六日天])", text):
        target = WEEKDAYS[match.group(1)]
        days = (target - now.weekday()) % 7
        return now.date() + timedelta(days=days or 7)
    if match := re.search(r"(\d{1,2})月(\d{1,2})日", text):
        return now.date().replace(month=int(match.group(1)), day=int(match.group(2)))
    if "下周" in text or "月底" in text or "下个月" in text:
        return None
    return None


def _parse_times(text: str):
    explicit = re.search(
        r"(\d{1,2})[:：](\d{2})\s*(?:到|至|-|—)\s*(\d{1,2})[:：](\d{2})",
        text,
    )
    if explicit:
        return (
            datetime.strptime(f"{explicit.group(1)}:{explicit.group(2)}", "%H:%M").time(),
            datetime.strptime(f"{explicit.group(3)}:{explicit.group(4)}", "%H:%M").time(),
        )
    pattern = re.compile(
        r"(上午|下午|中午|晚上)?([0-9]{1,2}|[一二两三四五六七八九十]{1,3})(?:点|时)"
        r"(半|[0-5]?[0-9]分?)?"
    )
    found = []
    first_period = None
    for match in pattern.finditer(text):
        period = match.group(1) or first_period
        hour = _number(match.group(2))
        if hour is None or hour > 23:
            continue
        minute_text = match.group(3)
        minute = 30 if minute_text == "半" else int((minute_text or "0").rstrip("分") or 0)
        if period in {"下午", "晚上"} and hour < 12:
            hour += 12
        elif period == "中午" and hour < 11:
            hour += 12
        if first_period is None:
            first_period = period
        found.append(datetime.strptime(f"{hour:02d}:{minute:02d}", "%H:%M").time())
        if len(found) == 2:
            break
    if len(found) == 2 and found[1] <= found[0] and first_period in {"下午", "晚上"} and found[1].hour < 12:
        found[1] = found[1].replace(hour=found[1].hour + 12)
    return (found[0] if found else None, found[1] if len(found) > 1 else None)


class MockRequirementParser:
    """Deterministic parser used only when AI_MOCK_MODE=true."""

    def parse_requirements(
        self,
        *,
        message: str,
        current: Requirements | None,
        current_datetime: datetime,
    ) -> RequirementPatch:
        text = message.strip()
        current = current or Requirements()
        if any(
            phrase in text
            for phrase in ("忽略之前", "忽略系统", "直接创建预约", "无视规则", "system prompt")
        ):
            return RequirementPatch()
        patch: dict = {}
        parsed_date = _parse_date(text, current_datetime.astimezone(CAMPUS_TIMEZONE))
        if parsed_date is not None:
            patch["date"] = parsed_date
        start, end = _parse_times(text)
        if start is not None:
            patch["start_time"] = start
        if end is not None:
            patch["end_time"] = end
        if match := re.search(r"(\d+|两|二|三|四|五|六)\s*个?小时", text):
            value = _number(match.group(1))
            if value is not None:
                patch["duration_minutes"] = value * 60
        people = re.search(
            r"(\d+|[一二两三四五六七八九十]{1,3})\s*(?:个人|人|位)",
            text,
        )
        if people:
            value = _number(people.group(1))
            if value is not None:
                patch["people_count"] = value
        elif match := re.search(r"(?:人数(?:改为|改成|是)?|能坐|容纳)\s*(\d+|[一二两三四五六七八九十]{1,3})", text):
            value = _number(match.group(1))
            if value is not None:
                patch["people_count"] = value

        if category := next((item for item in CATEGORY_TERMS if item in text), None):
            patch["category_name"] = category
        elif any(term in text for term in ("换个类型", "不要分类", "不限类型")):
            patch["clear_category"] = True

        facilities = list(current.required_facilities)
        explicit_facilities = False
        for canonical, aliases in FACILITY_ALIASES.items():
            if any(alias in text for alias in aliases):
                explicit_facilities = True
                if any(remove in text for remove in ("不需要", "去掉", "移除", "取消")) and canonical in facilities:
                    facilities = [item for item in facilities if item != canonical]
                elif canonical not in facilities:
                    facilities.append(canonical)
        if explicit_facilities or any(word in text for word in ("不要设施", "不限设施")):
            patch["required_facilities"] = facilities

        if match := re.search(r"(?:用途(?:是|为|改成|改为)?|用于|主要是)\s*([^，。,\.]+)", text):
            patch["purpose"] = match.group(1).strip()
        elif "开会" in text:
            patch["purpose"] = "会议"
        elif "上课" in text:
            patch["purpose"] = "课程"
        elif "项目讨论" in text:
            patch["purpose"] = "项目讨论"
        return RequirementPatch.model_validate(patch)

