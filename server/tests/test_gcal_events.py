"""Google Calendar events: API items -> event dicts, per-day selection, and
the DataSource that fetches them. The API client is a fake; nothing here
touches the network."""
import datetime as dt
import logging
from zoneinfo import ZoneInfo

import pytest
from epd_server.source import DataSource

from gcal.events import GoogleCalendarSource, events_on, parse_event

BERLIN = ZoneInfo("Europe/Berlin")


def timed(summary, start, end):
    return {"summary": summary, "start": {"dateTime": start}, "end": {"dateTime": end}}


def all_day(summary, start, end):
    return {"summary": summary, "start": {"date": start}, "end": {"date": end}}


def test_timed_event_is_converted_to_the_display_timezone():
    ev = parse_event(timed("Dentist", "2026-10-05T07:30:00Z", "2026-10-05T08:15:00Z"), BERLIN)
    assert ev["summary"] == "Dentist"
    assert ev["start"] == dt.datetime(2026, 10, 5, 9, 30, tzinfo=BERLIN)
    assert ev["end"] == dt.datetime(2026, 10, 5, 10, 15, tzinfo=BERLIN)
    assert ev["all_day"] is False
    assert ev["multi_day"] is False


def test_all_day_event_starts_at_local_midnight_whatever_the_process_timezone(monkeypatch):
    monkeypatch.setenv("TZ", "America/Los_Angeles")
    ev = parse_event(all_day("Holiday", "2026-10-05", "2026-10-06"), BERLIN)
    assert ev["start"] == dt.datetime(2026, 10, 5, 0, 0, tzinfo=BERLIN)
    assert ev["all_day"] is True


def test_single_day_all_day_event_ends_on_its_own_day():
    ev = parse_event(all_day("Holiday", "2026-10-05", "2026-10-06"), BERLIN)
    assert ev["end"].date() == dt.date(2026, 10, 5)
    assert ev["multi_day"] is False


def test_multi_day_all_day_event_ends_on_its_last_day():
    ev = parse_event(all_day("Trip", "2026-10-05", "2026-10-08"), BERLIN)
    assert ev["end"].date() == dt.date(2026, 10, 7)
    assert ev["multi_day"] is True


def test_timed_event_ending_at_midnight_does_not_spill_into_the_next_day():
    ev = parse_event(timed("Party", "2026-10-05T22:00:00+02:00", "2026-10-06T00:00:00+02:00"), BERLIN)
    assert ev["end"].date() == dt.date(2026, 10, 5)
    assert ev["multi_day"] is False


def test_timed_event_ending_after_midnight_is_multi_day():
    ev = parse_event(timed("Party", "2026-10-05T22:00:00+02:00", "2026-10-06T01:00:00+02:00"), BERLIN)
    assert ev["end"] == dt.datetime(2026, 10, 6, 1, 0, tzinfo=BERLIN)
    assert ev["multi_day"] is True


def test_zero_length_event_at_midnight_keeps_its_end():
    ev = parse_event(timed("Marker", "2026-10-05T00:00:00+02:00", "2026-10-05T00:00:00+02:00"), BERLIN)
    assert ev["end"] >= ev["start"]


def test_missing_summary_gets_a_placeholder():
    item = timed("x", "2026-10-05T09:00:00+02:00", "2026-10-05T10:00:00+02:00")
    del item["summary"]
    assert parse_event(item, BERLIN)["summary"] == "(No title)"


def _event(start, end, summary="e"):
    return parse_event(timed(summary, start, end), BERLIN)


def test_events_on_keeps_events_touching_the_date_in_start_order():
    later = _event("2026-10-05T15:00:00+02:00", "2026-10-05T16:00:00+02:00", "later")
    earlier = _event("2026-10-05T09:00:00+02:00", "2026-10-05T10:00:00+02:00", "earlier")
    other_day = _event("2026-10-06T09:00:00+02:00", "2026-10-06T10:00:00+02:00", "other")
    picked = events_on([later, other_day, earlier], dt.date(2026, 10, 5))
    assert [e["summary"] for e in picked] == ["earlier", "later"]


def test_events_on_includes_multi_day_events_on_every_day_they_cover():
    trip = parse_event(all_day("Trip", "2026-10-04", "2026-10-07"), BERLIN)
    for day in (4, 5, 6):
        assert events_on([trip], dt.date(2026, 10, day)) == [trip]
    assert events_on([trip], dt.date(2026, 10, 7)) == []
    assert events_on([trip], dt.date(2026, 10, 3)) == []


def test_events_on_puts_all_day_events_before_timed_ones():
    timed_ev = _event("2026-10-05T00:30:00+02:00", "2026-10-05T01:00:00+02:00", "timed")
    all_day_ev = parse_event(all_day("allday", "2026-10-05", "2026-10-06"), BERLIN)
    assert [e["summary"] for e in events_on([timed_ev, all_day_ev], dt.date(2026, 10, 5))] == [
        "allday", "timed"]


class FakeService:
    """The slice of the Calendar API client the source uses."""

    def __init__(self, items_by_calendar):
        self.items_by_calendar = items_by_calendar
        self.calls = []

    def events(self):
        return self

    def list(self, **kwargs):
        self.calls.append(kwargs)
        calendar_id = kwargs["calendarId"]
        items = self.items_by_calendar[calendar_id]
        if isinstance(items, Exception):
            raise items
        return type("Request", (), {"execute": lambda _self: {"items": items}})()


NOW = dt.datetime(2026, 10, 5, 14, 0, tzinfo=BERLIN)


def make_source(service, calendar_ids=("a", "b"), **kwargs):
    return GoogleCalendarSource(
        calendar_ids=list(calendar_ids), tz=BERLIN, service=service, now=lambda: NOW, **kwargs)


def test_source_is_a_datasource_providing_calendar_events():
    source = make_source(FakeService({"a": [], "b": []}))
    assert isinstance(source, DataSource)
    assert set(source.datasets()) == {"calendar_events"}


def test_source_queries_from_local_midnight_today_to_the_end_of_tomorrow():
    service = FakeService({"a": [], "b": []})
    make_source(service).datasets()["calendar_events"]()
    for call in service.calls:
        assert call["timeMin"] == "2026-10-05T00:00:00+02:00"
        assert call["timeMax"] == "2026-10-07T00:00:00+02:00"
        assert call["singleEvents"] is True
        assert call["orderBy"] == "startTime"
    assert [c["calendarId"] for c in service.calls] == ["a", "b"]


def test_source_merges_calendars_in_start_order():
    service = FakeService({
        "a": [timed("second", "2026-10-05T15:00:00+02:00", "2026-10-05T16:00:00+02:00")],
        "b": [timed("first", "2026-10-05T09:00:00+02:00", "2026-10-05T10:00:00+02:00")],
    })
    events = make_source(service).datasets()["calendar_events"]()
    assert [e["summary"] for e in events] == ["first", "second"]


def test_source_returns_no_events_and_logs_when_one_calendar_fails(caplog):
    service = FakeService({
        "a": RuntimeError("quota exceeded"),
        "b": [timed("kept", "2026-10-05T09:00:00+02:00", "2026-10-05T10:00:00+02:00")],
    })
    with caplog.at_level(logging.WARNING):
        events = make_source(service).datasets()["calendar_events"]()
    assert [e["summary"] for e in events] == ["kept"]
    assert "a" in caplog.text and "quota exceeded" in caplog.text


def test_source_returns_no_events_when_the_client_cannot_be_built(caplog):
    def broken_factory():
        raise FileNotFoundError("service.json")

    source = GoogleCalendarSource(
        calendar_ids=["a"], tz=BERLIN, service_factory=broken_factory, now=lambda: NOW)
    with caplog.at_level(logging.WARNING):
        assert source.datasets()["calendar_events"]() == []
    assert "service.json" in caplog.text


def test_source_builds_the_client_once_and_only_when_first_fetched():
    built = []

    def factory():
        built.append(1)
        return FakeService({"a": []})

    source = GoogleCalendarSource(
        calendar_ids=["a"], tz=BERLIN, service_factory=factory, now=lambda: NOW)
    assert built == []
    fetch = source.datasets()["calendar_events"]
    fetch()
    fetch()
    assert built == [1]


def test_local_google_package_does_not_hide_the_auth_libraries():
    pytest.importorskip("googleapiclient")
    import google.api  # noqa: F401  (this project's static maps module)
    import google.oauth2.service_account  # noqa: F401


def test_source_looks_the_configured_number_of_days_ahead():
    service = FakeService({"a": [], "b": []})
    make_source(service, days=7).datasets()["calendar_events"]()
    assert {c["timeMax"] for c in service.calls} == {"2026-10-12T00:00:00+02:00"}


def test_upcoming_events_start_after_the_day_in_start_order():
    from gcal.events import parse_event, upcoming_events

    def timed(summary, start):
        return parse_event({"summary": summary, "start": {"dateTime": start},
                            "end": {"dateTime": start}}, BERLIN)

    events = [
        timed("Later", "2026-10-07T09:00:00+02:00"),
        timed("Today", "2026-10-05T18:00:00+02:00"),
        timed("Tomorrow", "2026-10-06T08:00:00+02:00"),
    ]
    got = upcoming_events(events, dt.date(2026, 10, 5))
    assert [e["summary"] for e in got] == ["Tomorrow", "Later"]
