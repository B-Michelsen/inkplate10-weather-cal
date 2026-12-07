"""The events list on the today and tomorrow pages."""
import datetime as dt
from zoneinfo import ZoneInfo

from bs4 import BeautifulSoup
from freezegun import freeze_time

from gcal.events import parse_event
from tests.html import one
from views.today import TodayPage
from views.tomorrow import TomorrowPage
from weather.mock.mock import MockWeatherService

WIDTH, HEIGHT = 825, 1200
MAP_URL = "https://example.test/staticmap"
BERLIN = ZoneInfo("Europe/Berlin")


def timed(summary, start, end):
    return parse_event(
        {"summary": summary, "start": {"dateTime": start}, "end": {"dateTime": end}}, BERLIN)


def all_day(summary, start, end):
    return parse_event(
        {"summary": summary, "start": {"date": start}, "end": {"date": end}}, BERLIN)


TODAY_EVENTS = [
    all_day("Public holiday", "2026-05-21", "2026-05-22"),
    timed("Dentist", "2026-05-21T09:30:00+02:00", "2026-05-21T10:15:00+02:00"),
    timed("Piano <b>lesson</b>", "2026-05-21T16:00:00+02:00", "2026-05-21T17:00:00+02:00"),
]
TOMORROW_EVENTS = [timed("Dinner", "2026-05-22T19:00:00+02:00", "2026-05-22T21:00:00+02:00")]


LATER_EVENTS = [
    timed("Concert", "2026-05-23T20:00:00+02:00", "2026-05-23T22:00:00+02:00"),
    all_day("Holiday", "2026-05-25", "2026-05-26"),
]


def render_today(events=None, **page_kwargs):
    with freeze_time("2026-05-21 09:00:00"):
        summary = MockWeatherService(metric=True).get_daily_summary()
        page = TodayPage(WIDTH, HEIGHT, **page_kwargs)
        kwargs = {} if events is None else {"calendar_events": events}
        page.template(map_url=MAP_URL, daily_summary=summary, **kwargs)
        return BeautifulSoup(str(page.airium), "html.parser")


def render_tomorrow(events):
    with freeze_time("2026-05-21 09:00:00"):
        forecasts = MockWeatherService(metric=True).get_5day_forecast()
        page = TomorrowPage(WIDTH, HEIGHT)
        page.template(map_url=MAP_URL, daily_forecasts=forecasts, calendar_events=events)
        return BeautifulSoup(str(page.airium), "html.parser")


def test_today_page_requires_calendar_events():
    assert "calendar_events" in TodayPage.requires
    assert "calendar_events" in TomorrowPage.requires


def test_today_page_lists_only_todays_events():
    soup = render_today(TODAY_EVENTS + TOMORROW_EVENTS)
    titles = [t.get_text() for t in soup.select("#day-events .event-title")]
    assert titles == ["Public holiday", "Dentist", "Piano <b>lesson</b>"]


def test_event_times_are_24_hour_and_all_day_events_say_so():
    soup = render_today(TODAY_EVENTS)
    times = [t.get_text() for t in soup.select("#day-events .event-time")]
    assert times == ["All day", "09:30", "16:00"]


def test_event_titles_are_escaped():
    soup = render_today(TODAY_EVENTS)
    assert soup.select("#day-events b") == []


def test_no_events_block_when_nothing_is_on():
    assert render_today([]).find(id="day-events") is None
    assert render_today(TOMORROW_EVENTS).find(id="day-events") is None


def test_page_renders_without_a_calendar_events_dataset():
    assert render_today(None).find(id="day-events") is None


def test_events_beyond_the_cap_are_summarised():
    soup = render_today(TODAY_EVENTS, max_events=2)
    assert len(soup.select("#day-events .day-event")) == 2
    assert one(soup, id="day-events-more").get_text() == "+1 more"


def test_no_more_line_when_everything_fits():
    assert render_today(TODAY_EVENTS, max_events=3).find(id="day-events-more") is None


def test_multi_day_event_says_when_it_ends():
    trip = all_day("Trip", "2026-05-20", "2026-05-24")
    soup = render_today([trip])
    assert one(soup, class_="event-until").get_text() == "until Sat 23 May"


def test_single_day_event_has_no_until():
    assert render_today(TODAY_EVENTS).find(class_="event-until") is None


def test_tomorrow_page_lists_only_tomorrows_events():
    soup = render_tomorrow(TODAY_EVENTS + TOMORROW_EVENTS)
    titles = [t.get_text() for t in soup.select("#day-events .event-title")]
    assert titles == ["Dinner"]
    assert [t.get_text() for t in soup.select("#day-events .event-time")] == ["19:00"]


def test_today_page_lists_upcoming_events_below_todays_in_one_agenda():
    soup = render_today(TODAY_EVENTS + TOMORROW_EVENTS + LATER_EVENTS)
    agenda = one(soup, id="day-agenda")
    assert [c.get("id") for c in agenda.find_all("ul", recursive=False)] == [
        "day-events", "day-upcoming"]
    titles = [t.get_text() for t in soup.select("#day-upcoming .event-title")]
    assert titles == ["Dinner", "Concert", "Holiday"]


def test_upcoming_events_are_labelled_with_their_day_and_time():
    soup = render_today(TOMORROW_EVENTS + LATER_EVENTS)
    days = [t.get_text() for t in soup.select("#day-upcoming .event-time")]
    assert days == ["Fri 22", "Sat 23", "Mon 25"]
    ats = [t.get_text() for t in soup.select("#day-upcoming .event-at")]
    assert ats == ["19:00", "20:00"]


def test_upcoming_events_beyond_the_cap_are_summarised():
    soup = render_today(TOMORROW_EVENTS + LATER_EVENTS, max_upcoming=2)
    assert len(soup.select("#day-upcoming .day-event")) == 2
    assert one(soup, id="day-upcoming-more").get_text() == "+1 more"


def test_upcoming_block_appears_without_todays_events():
    soup = render_today(TOMORROW_EVENTS)
    assert soup.find(id="day-events") is None
    assert soup.find(id="day-upcoming") is not None


def test_no_upcoming_block_when_nothing_is_coming_up():
    assert render_today(TODAY_EVENTS).find(id="day-upcoming") is None


def test_tomorrow_page_has_no_upcoming_block():
    assert render_tomorrow(TODAY_EVENTS + TOMORROW_EVENTS + LATER_EVENTS).find(id="day-upcoming") is None


def test_todays_events_and_upcoming_events_have_headings_above_their_lists():
    soup = render_today(TODAY_EVENTS + LATER_EVENTS)
    today = one(soup, id="day-events-heading")
    upcoming = one(soup, id="day-upcoming-heading")
    assert today.get_text() == "Today"
    assert upcoming.get_text() == "Upcoming events"
    assert today.find_next_sibling().get("id") == "day-events"
    assert upcoming.find_next_sibling().get("id") == "day-upcoming"


def test_a_heading_is_only_shown_with_its_list():
    soup = render_today(TODAY_EVENTS)
    assert soup.find(id="day-events-heading") is not None
    assert soup.find(id="day-upcoming-heading") is None


def test_tomorrow_pages_events_are_headed_tomorrow():
    soup = render_tomorrow(TODAY_EVENTS + TOMORROW_EVENTS)
    assert one(soup, id="day-events-heading").get_text() == "Tomorrow"
