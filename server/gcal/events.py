"""Google Calendar events as a dataset for the pages.

Events are plain dicts with ``summary``, ``start`` and ``end`` (timezone-aware,
in the display timezone), ``all_day`` and ``multi_day``. A midnight end is
treated as the end of the previous day, which is how the API ends all-day
events and how people read a 22:00-00:00 event.
"""
import datetime as dt
import logging
from typing import Any, Callable, Mapping

from epd_server.source import DataSource, Fetcher

log = logging.getLogger("server")

SCOPES = ["https://www.googleapis.com/auth/calendar.readonly"]
NO_TITLE = "(No title)"


def _midnight(day: dt.date, tz: dt.tzinfo) -> dt.datetime:
    return dt.datetime.combine(day, dt.time.min, tzinfo=tz)


def _moment(value: Mapping[str, str], tz: dt.tzinfo) -> dt.datetime:
    if "dateTime" in value:
        return dt.datetime.fromisoformat(value["dateTime"]).astimezone(tz)
    return _midnight(dt.date.fromisoformat(value["date"]), tz)


def parse_event(item: Mapping[str, Any], tz: dt.tzinfo) -> dict:
    """Turn one Calendar API event into an event dict."""
    start = _moment(item["start"], tz)
    end = _moment(item["end"], tz)
    if end > start and end.timetz().replace(tzinfo=None) == dt.time.min:
        end = dt.datetime.combine(end.date() - dt.timedelta(days=1), dt.time.max, tzinfo=tz)
    return {
        "summary": item.get("summary") or NO_TITLE,
        "start": start,
        "end": end,
        "all_day": "date" in item["start"],
        "multi_day": start.date() != end.date(),
    }


def events_on(events: list[dict], day: dt.date) -> list[dict]:
    """The events touching ``day``: all-day ones first, then by start time."""
    touching = [e for e in events if e["start"].date() <= day <= e["end"].date()]
    return sorted(touching, key=lambda e: (not e["all_day"], e["start"]))


def upcoming_events(events: list[dict], day: dt.date) -> list[dict]:
    """The events starting after ``day``, in start order."""
    return sorted((e for e in events if e["start"].date() > day), key=lambda e: e["start"])


def service_account_client(path: str):
    """A Calendar API client signed in with the service account key at ``path``."""
    from google.oauth2 import service_account
    from googleapiclient.discovery import build

    creds = service_account.Credentials.from_service_account_file(path, scopes=SCOPES)
    return build("calendar", "v3", credentials=creds, cache_discovery=False)


class GoogleCalendarSource(DataSource):
    """Provides ``calendar_events``: the events of the next ``days`` days
    (today included) from every configured calendar, in start order.

    A calendar that cannot be read is logged and skipped, so a calendar
    problem never stops the weather pages from rendering.
    """

    def __init__(
        self,
        calendar_ids: list[str],
        tz: dt.tzinfo,
        service: Any = None,
        service_factory: Callable[[], Any] | None = None,
        service_account_file: str | None = None,
        now: Callable[[], dt.datetime] | None = None,
        days: int = 2,
    ):
        self.calendar_ids = calendar_ids
        self.days = days
        self.tz = tz
        self._service = service
        self._service_factory = service_factory or (
            lambda: service_account_client(service_account_file)
        )
        self._now = now or (lambda: dt.datetime.now(tz))

    def datasets(self) -> Mapping[str, Fetcher]:
        return {"calendar_events": self.fetch}

    def _client(self):
        if self._service is None:
            self._service = self._service_factory()
        return self._service

    def fetch(self) -> list[dict]:
        today = self._now().astimezone(self.tz).date()
        time_min = _midnight(today, self.tz).isoformat()
        time_max = _midnight(today + dt.timedelta(days=self.days), self.tz).isoformat()
        try:
            service = self._client()
        except Exception as exc:
            log.warning("Google Calendar unavailable: %s", exc)
            return []

        events: list[dict] = []
        for calendar_id in self.calendar_ids:
            try:
                response = service.events().list(
                    calendarId=calendar_id, timeMin=time_min, timeMax=time_max,
                    singleEvents=True, orderBy="startTime",
                ).execute()
                events += [parse_event(item, self.tz) for item in response.get("items", [])]
            except Exception as exc:
                log.warning("Could not read calendar %s: %s", calendar_id, exc)
        return sorted(events, key=lambda e: e["start"])
