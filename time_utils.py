"""Время сеансов — Europe/Moscow; технические события — UTC."""

from datetime import datetime
from zoneinfo import ZoneInfo

THEATRE_TZ = ZoneInfo("Europe/Moscow")


def theatre_now():
    return datetime.now(THEATRE_TZ)


def parse_start(value):
    dt = datetime.fromisoformat(value)
    return dt.replace(tzinfo=THEATRE_TZ) if dt.tzinfo is None else dt.astimezone(THEATRE_TZ)


def has_started(value):
    return parse_start(value) <= theatre_now()
