"""A deliberately small, timezone-aware five-field cron parser and previewer."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

MONTHS = {
    "jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6,
    "jul": 7, "aug": 8, "sep": 9, "oct": 10, "nov": 11, "dec": 12,
}
WEEKDAYS = {"sun": 0, "mon": 1, "tue": 2, "wed": 3, "thu": 4, "fri": 5, "sat": 6}
ALIASES = {
    "@yearly": "0 0 1 1 *",
    "@annually": "0 0 1 1 *",
    "@monthly": "0 0 1 * *",
    "@weekly": "0 0 * * 0",
    "@daily": "0 0 * * *",
    "@midnight": "0 0 * * *",
    "@hourly": "0 * * * *",
}


class CronExpressionError(ValueError):
    """Raised when an expression is outside the documented cron subset."""


def _number(token: str, names: dict[str, int] | None, minimum: int, maximum: int, field: str) -> int:
    lower = token.lower()
    if names and lower in names:
        value = names[lower]
    else:
        try:
            if not token.isascii() or not token.isdecimal():
                raise ValueError
            value = int(token, 10)
        except ValueError as exc:
            raise CronExpressionError(f"Invalid {field} value: {token!r}.") from exc
    if not minimum <= value <= maximum:
        raise CronExpressionError(f"{field.capitalize()} value {token!r} is outside {minimum}-{maximum}.")
    return value


def _parse_field(
    expression: str,
    minimum: int,
    maximum: int,
    field: str,
    names: dict[str, int] | None = None,
    sunday_alias: bool = False,
) -> frozenset[int]:
    if not expression:
        raise CronExpressionError(f"The {field} field cannot be empty.")
    values: set[int] = set()
    for item in expression.split(","):
        if not item:
            raise CronExpressionError(f"Empty item in the {field} field.")
        pieces = item.split("/")
        if len(pieces) > 2:
            raise CronExpressionError(f"Invalid step expression {item!r} in the {field} field.")
        base = pieces[0]
        step = 1
        if len(pieces) == 2:
            try:
                if not pieces[1].isascii() or not pieces[1].isdecimal():
                    raise ValueError
                step = int(pieces[1], 10)
            except ValueError as exc:
                raise CronExpressionError(f"Invalid step in {item!r}.") from exc
            if step < 1:
                raise CronExpressionError("Step values must be positive integers.")

        if base == "*":
            start, end = minimum, maximum
        elif "-" in base:
            endpoints = base.split("-")
            if len(endpoints) != 2 or not all(endpoints):
                raise CronExpressionError(f"Invalid range {base!r} in the {field} field.")
            start = _number(endpoints[0], names, minimum, maximum, field)
            end = _number(endpoints[1], names, minimum, maximum, field)
            if end < start:
                raise CronExpressionError(f"Descending ranges are not supported: {base!r}.")
        else:
            if len(pieces) == 2:
                raise CronExpressionError(f"A step must follow '*' or a range, not a single value: {item!r}.")
            start = end = _number(base, names, minimum, maximum, field)

        for value in range(start, end + 1, step):
            if sunday_alias and value == 7:
                values.add(0)
            else:
                values.add(value)
    return frozenset(values)


@dataclass(frozen=True)
class CronSchedule:
    expression: str
    minutes: frozenset[int]
    hours: frozenset[int]
    days_of_month: frozenset[int]
    months: frozenset[int]
    days_of_week: frozenset[int]
    dom_is_star: bool
    dow_is_star: bool

    @classmethod
    def parse(cls, expression: str) -> "CronSchedule":
        if not isinstance(expression, str) or not expression.strip():
            raise CronExpressionError("Provide a cron expression.")
        normalized = expression.strip().lower()
        if normalized in ALIASES:
            normalized = ALIASES[normalized]
        elif normalized == "@reboot":
            raise CronExpressionError("@reboot cannot be previewed because it depends on daemon startup.")
        elif normalized.startswith("@"):
            raise CronExpressionError(f"Unsupported schedule alias: {expression!r}.")

        fields = normalized.split()
        if len(fields) != 5:
            raise CronExpressionError("Expected exactly five fields: minute hour day-of-month month day-of-week.")
        minute, hour, dom, month, dow = fields
        return cls(
            expression=expression.strip(),
            minutes=_parse_field(minute, 0, 59, "minute"),
            hours=_parse_field(hour, 0, 23, "hour"),
            days_of_month=_parse_field(dom, 1, 31, "day-of-month"),
            months=_parse_field(month, 1, 12, "month", MONTHS),
            days_of_week=_parse_field(dow, 0, 7, "day-of-week", WEEKDAYS, sunday_alias=True),
            dom_is_star=(dom == "*"),
            dow_is_star=(dow == "*"),
        )

    def matches(self, local: datetime) -> bool:
        if local.minute not in self.minutes or local.hour not in self.hours:
            return False
        return self.matches_date(local)

    def matches_date(self, local: datetime) -> bool:
        if local.month not in self.months:
            return False
        dom_match = local.day in self.days_of_month
        # Python Monday=0; cron Sunday=0.
        cron_weekday = (local.weekday() + 1) % 7
        dow_match = cron_weekday in self.days_of_week
        if self.dom_is_star and self.dow_is_star:
            day_match = True
        elif self.dom_is_star:
            day_match = dow_match
        elif self.dow_is_star:
            day_match = dom_match
        else:
            # Traditional cron runs when either restricted day field matches.
            day_match = dom_match or dow_match
        return day_match


def resolve_timezone(name: str) -> ZoneInfo:
    try:
        return ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError) as exc:
        raise ValueError(f"Unknown IANA time zone: {name!r}. Use a name such as Europe/Paris or UTC.") from exc


def next_runs(
    expression: str,
    zone_name: str,
    after: datetime,
    count: int = 5,
    max_years: int = 8,
) -> list[datetime]:
    if after.tzinfo is None or after.utcoffset() is None:
        raise ValueError("The reference datetime must include an explicit UTC offset, for example 2026-12-19T17:00:00+01:00.")
    if not 1 <= count <= 50:
        raise ValueError("Count must be between 1 and 50.")
    if not 1 <= max_years <= 20:
        raise ValueError("Search horizon must be between 1 and 20 years.")

    schedule = CronSchedule.parse(expression)
    zone = resolve_timezone(zone_name)
    after_utc = after.astimezone(timezone.utc)
    candidate = after_utc.replace(second=0, microsecond=0) + timedelta(minutes=1)
    deadline = candidate + timedelta(days=366 * max_years)
    found: list[datetime] = []

    # Skip entire UTC days when even the extreme legal offsets cannot
    # reach an eligible local date. Keep minute scanning on transition days.
    minute = timedelta(minutes=1)
    day = timedelta(days=1)
    while candidate <= deadline and len(found) < count:
        midnight = candidate.replace(hour=0, minute=0)
        end = min(midnight + day, deadline + minute)
        if any(schedule.matches_date(d) for d in (midnight - day, midnight, midnight + day)):
            while candidate < end and len(found) < count:
                local = candidate.astimezone(zone)
                if schedule.matches(local):
                    found.append(local)
                candidate += minute
        else:
            candidate = end

    if len(found) < count:
        raise ValueError(
            f"Only {len(found)} matching run(s) found within the {max_years}-year search horizon. "
            "Increase the horizon for very infrequent schedules."
        )
    return found
