"""
HTML structure check for `TomorrowPage.template()`.

We feed mock weather data into the template, then serialize the underlying
`airium` document and assert its structure with BeautifulSoup. Selenium /
Chromium rendering is *not* invoked here — that's covered by the end-to-end
docker run separately.
"""
import datetime as dt

import pytest
from bs4 import BeautifulSoup
from freezegun import freeze_time

from tests.html import attr, one
from views.tomorrow import TomorrowPage
from weather.mock.mock import MockWeatherService

WIDTH = 825
HEIGHT = 1200


def _get_tomorrow_forecast():
    """Return the tomorrow entry from the mock 5-day forecast."""
    with freeze_time("2026-05-19 09:00:00"):
        weather = MockWeatherService(metric=True)
        forecasts = weather.get_5day_forecast()
    # index 1 = tomorrow when frozen at 2026-05-19
    return forecasts[1]


@pytest.fixture
def tomorrow_forecast():
    return _get_tomorrow_forecast()


@pytest.fixture
def rendered_html(tomorrow_forecast):
    """Render the tomorrow template and return the HTML string."""
    with freeze_time("2026-05-19 09:00:00"):
        page = TomorrowPage(WIDTH, HEIGHT)
        page.template(
            map_url="https://example.test/staticmap?center=51.9,-8.5",
            tomorrow_forecast=tomorrow_forecast,
        )
        return str(page.airium)


def test_html_is_well_formed(rendered_html):
    assert rendered_html.startswith("<!DOCTYPE html>")
    soup = BeautifulSoup(rendered_html, "html.parser")
    assert soup.html is not None
    assert soup.head is not None
    assert soup.body is not None


def test_inner_canvas_wrapper_and_layout_variables_present(rendered_html):
    soup = BeautifulSoup(rendered_html, "html.parser")
    outer = soup.find("div", class_="inner-canvas-outer")
    inner = soup.find("div", class_="inner-canvas")
    assert outer is not None
    assert inner is not None
    assert inner.find(id="day-map-wrapper") is not None
    style = attr(one(soup, "body"), "style")
    assert "--outer-width:825px" in style
    assert "--outer-height:1200px" in style


def test_top_banner_shows_tomorrow_date(rendered_html):
    """Date is rendered inside the hero section in tomorrow-body."""
    soup = BeautifulSoup(rendered_html, "html.parser")

    # No floating header over the map
    assert soup.find(id="tomorrow-header") is None
    assert soup.find(id="tomorrow-label") is None

    # Date is inside the hero
    hero = soup.find(id="day-hero")
    assert hero is not None
    date_el = hero.find(id="day-date")
    assert date_el is not None
    date_text = date_el.get_text(strip=True)
    # Frozen at 2026-05-19, so tomorrow is Wednesday 20 May
    assert "Wednesday" in date_text
    assert "20" in date_text
    assert "May" in date_text


def test_no_floating_date_on_map(rendered_html):
    """No numcircle overlays — no top-banner, temp, or icon-container."""
    soup = BeautifulSoup(rendered_html, "html.parser")
    assert soup.find(id="top-banner") is None
    assert soup.find(id="temp") is None
    assert soup.find(id="icon-container") is None


def test_map_image_uses_provided_url(rendered_html):
    soup = BeautifulSoup(rendered_html, "html.parser")
    img = soup.find(id="map")
    assert img is not None
    assert img["src"] == "https://example.test/staticmap?center=51.9,-8.5"


def test_phrase_section_present_when_phrases_available(rendered_html, tomorrow_forecast):
    """Mock service always provides phrases, so the hero phrase should render."""
    soup = BeautifulSoup(rendered_html, "html.parser")
    hero = soup.find(id="day-hero")
    assert hero is not None
    assert soup.find(id="day-phrase") is not None
    # night-phrase has been removed from the template
    assert soup.find(id="night-phrase") is None


def test_hero_shows_temp_and_icon(rendered_html, tomorrow_forecast):
    soup = BeautifulSoup(rendered_html, "html.parser")
    hero = soup.find(id="day-hero")
    assert hero is not None

    # Large temperature value in the hero
    temp_main = soup.find(id="day-temp-main")
    assert temp_main is not None
    assert str(tomorrow_forecast["temperature"]["max"]) in temp_main.get_text()

    # Weather icon inside hero
    assert hero.find("img", id="day-icon") is not None


def test_no_phrase_section_when_phrases_absent(rendered_html):
    """When both phrases are None the phrase elements should not be rendered."""
    fc = _get_tomorrow_forecast()
    fc["day_phrase"] = None
    fc["night_phrase"] = None

    page = TomorrowPage(WIDTH, HEIGHT)
    page.template(
        map_url="https://example.test/staticmap",
        tomorrow_forecast=fc,
    )
    html = str(page.airium)
    soup = BeautifulSoup(html, "html.parser")
    assert soup.find(id="day-phrase") is None
    assert soup.find(id="night-phrase") is None


# ── Hour by hour ─────────────────────────────────────────────────────

def _hour(day, hour, temp=12, rain=30):
    return {"dt": dt.datetime(2026, 5, day, hour), "icon": f"icon/{hour}.png",
            "temperature": {"unit": "°C", "value": temp}, "rain_probability": rain}


def _render(hours):
    with freeze_time("2026-05-19 09:00:00"):
        page = TomorrowPage(WIDTH, HEIGHT)
        page.template(map_url="map.png", tomorrow_forecast=_get_tomorrow_forecast(),
                      tomorrow_hourly_forecasts=hours)
        return BeautifulSoup(str(page.airium), "html.parser")


def test_tomorrow_page_requires_tomorrows_hours():
    assert "tomorrow_hourly_forecasts" in TomorrowPage.requires


def test_hours_start_at_6am_and_stay_on_tomorrow():
    hours = [_hour(19, 23), _hour(20, 5), _hour(20, 6), _hour(20, 7), _hour(20, 23), _hour(21, 6)]
    soup = _render(hours)
    assert [t.get_text() for t in soup.select("#day-hours .hour-time")] == ["6am", "7am", "11pm"]


def test_each_hour_shows_its_icon_temperature_and_chance_of_rain():
    column = one(_render([_hour(20, 6, temp=-2, rain=45)]), class_="day-hour")
    assert attr(one(column, "img"), "src") == "icon/6.png"
    assert one(column, class_="hour-temp").get_text() == "-2°"
    assert one(column, class_="hour-rain").get_text() == "45%"


def test_the_weather_is_at_the_top_with_the_hours_below_it():
    soup = _render([_hour(20, 6)])
    body = one(soup, id="day-body")
    assert "weather-on-top" in body["class"]
    ids = [child.get("id") for child in body.find_all(recursive=False)]
    assert ids.index("day-hero") < ids.index("day-hours")


def test_no_hours_block_without_hours_from_6am():
    soup = _render([_hour(20, 3)])
    assert soup.find(id="day-hours") is None
    assert "weather-on-top" in one(soup, id="day-body")["class"]


def test_today_page_keeps_its_layout():
    from views.today import TodayPage
    page = TodayPage(WIDTH, HEIGHT)
    page.template(map_url="map.png", daily_summary=MockWeatherService(metric=True).get_daily_summary())
    soup = BeautifulSoup(str(page.airium), "html.parser")
    assert "weather-on-top" not in one(soup, id="day-body")["class"]
    assert soup.find(id="day-hours") is None
