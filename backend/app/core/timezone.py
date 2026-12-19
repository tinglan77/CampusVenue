from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

CAMPUS_TIMEZONE = ZoneInfo("Asia/Shanghai")
CAMPUS_UTC_OFFSET = "+08:00"


def campus_now() -> datetime:
    return datetime.now(CAMPUS_TIMEZONE).replace(microsecond=0)


def require_campus_aware(value: datetime) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("时间必须包含时区信息")
    return value.astimezone(CAMPUS_TIMEZONE)


def to_campus_naive(value: datetime) -> datetime:
    """Convert an aware datetime to the naive value stored in MySQL."""
    return require_campus_aware(value).replace(tzinfo=None)


def from_campus_naive(value: datetime) -> datetime:
    """Attach the campus timezone to a naive MySQL datetime value."""
    if value.tzinfo is not None:
        return value.astimezone(CAMPUS_TIMEZONE)
    return value.replace(tzinfo=CAMPUS_TIMEZONE)


def campus_day_bounds(day: date) -> tuple[datetime, datetime]:
    start = datetime.combine(day, time.min)
    return start, start + timedelta(days=1)


def combine_campus_datetime(
    campus_datetime: datetime,
    clock: time,
) -> datetime:
    return datetime.combine(campus_datetime.date(), clock)

