from datetime import date, datetime
from zoneinfo import ZoneInfo


def today_algiers() -> date:
    return datetime.now(ZoneInfo("Africa/Algiers")).date()
