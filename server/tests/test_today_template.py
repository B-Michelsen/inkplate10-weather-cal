"""
HTML structure tests for `TodayPage.template()`.
Verifies that daily summary data is correctly adapted into the day layout.
"""
import datetime as dt

import pytest
from bs4 import BeautifulSoup
from freezegun import freeze_time

from tests.html import attr, one
from views.page import landscape_geometry
from views.today import TodayPage
from weather.mock.mock import MockWeatherService

WIDTH = 825
HEIGHT = 1200

MAP_URL = "https://example.test/staticmap?center=51.9,-8.5"


def _get_daily_summary():
    with freeze_time("2026-05-21 09:00:00"):
        weather = MockWeatherService(metric=True)
        return weather.get_daily_summary()


@pytest.fixture
def daily_summary():
    return _get_daily_summary()


@pytest.fixture
def rendered_html(daily_summary):
    with freeze_time("2026-05-21 09:00:00"):
        page = TodayPage(WIDTH, HEIGHT)
        page.template(
            map_url=MAP_URL,
            daily_summary=daily_summary,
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


def test_loads_day_and_today_css(rendered_html):
    soup = BeautifulSoup(rendered_html, "html.parser")
    hrefs = [link["href"] for link in soup.find_all("link", rel="stylesheet")]
    assert "styles.css" in hrefs
    assert "simplified.css" in hrefs


def test_map_image_uses_provided_url(rendered_html):
    soup = BeautifulSoup(rendered_html, "html.parser")
    img = soup.find(id="map")
    assert img is not None
    assert img["src"] == MAP_URL


def test_hero_shows_daily_max_temperature(rendered_html, daily_summary):
    soup = BeautifulSoup(rendered_html, "html.parser")
    temp_main = soup.find(id="day-temp-main")
    assert temp_main is not None
    assert str(daily_summary["temperature"]["max"]) in temp_main.get_text()


def test_shows_only_the_real_temperature(rendered_html, daily_summary):
    assert daily_summary["temperature"]["feels_like"] is not None
    assert "Feels like" not in rendered_html


def test_phrase_absent_when_daily_summary_has_no_phrase(rendered_html):
    soup = BeautifulSoup(rendered_html, "html.parser")
    phrase = soup.find(id="day-phrase")
    assert phrase is None


def test_hero_has_icon(rendered_html):
    soup = BeautifulSoup(rendered_html, "html.parser")
    hero = soup.find(id="day-hero")
    assert hero is not None
    assert hero.find("img", id="day-icon") is not None


def test_date_shown_in_hero(rendered_html):
    soup = BeautifulSoup(rendered_html, "html.parser")
    date_el = soup.find(id="day-date")
    assert date_el is not None
    text = date_el.get_text()
    assert "Thursday" in text
    assert "21" in text
    assert "May" in text


def test_landscape_geometry_swaps_width_and_height_and_keeps_alignment():
    geometry = (825, 1200, 800, 1100, "left", "top")
    assert landscape_geometry(*geometry) == (1200, 825, 1100, 800, "left", "top")


def test_landscape_page_declares_landscape_canvas(daily_summary):
    with freeze_time("2026-05-21 09:00:00"):
        page = TodayPage(*landscape_geometry(WIDTH, HEIGHT, WIDTH, HEIGHT, "center", "center"))
        page.template(map_url=MAP_URL, daily_summary=daily_summary)
    style = attr(one(BeautifulSoup(str(page.airium), "html.parser"), "body"), "style")
    assert "--outer-width:1200px" in style
    assert "--outer-height:825px" in style


def _todo_html(daily_summary, items, **kwargs):
    with freeze_time("2026-05-21 09:00:00"):
        page = TodayPage(WIDTH, HEIGHT, **kwargs)
        page.template(map_url=MAP_URL, daily_summary=daily_summary, todo_items=items)
        return BeautifulSoup(str(page.airium), "html.parser")


def test_requires_todo_items():
    assert "todo_items" in TodayPage.requires


def test_todo_list_shows_each_item(daily_summary):
    soup = _todo_html(daily_summary, ["Buy milk", "Call dentist"])
    texts = [li.get_text(strip=True) for li in one(soup, id="day-todo").find_all("li")]
    assert texts == ["Buy milk", "Call dentist"]


def test_todo_list_is_inside_the_agenda(daily_summary):
    soup = _todo_html(daily_summary, ["Buy milk"])
    assert one(one(soup, id="day-agenda"), id="day-todo")


def test_todo_list_follows_the_events_in_the_agenda(daily_summary):
    with freeze_time("2026-05-21 09:00:00"):
        page = TodayPage(WIDTH, HEIGHT)
        event = {"summary": "Dentist", "start": dt.datetime(2026, 5, 21, 9, 30),
                 "end": dt.datetime(2026, 5, 21, 10), "all_day": False, "multi_day": False}
        page.template(map_url=MAP_URL, daily_summary=daily_summary, calendar_events=[event],
                      todo_items=["Buy milk"])
    agenda = one(BeautifulSoup(str(page.airium), "html.parser"), id="day-agenda")
    assert [c.get("id") for c in agenda.find_all(recursive=False) if c.get("id")][-1] == "day-todo"


def test_todo_list_is_capped_with_a_more_line(daily_summary):
    soup = _todo_html(daily_summary, ["a", "b", "c", "d"], max_todos=2)
    todo = one(soup, id="day-todo")
    assert [li.get_text(strip=True) for li in todo.find_all("li")] == ["a", "b", "+2 more"]


def test_todo_items_are_escaped(daily_summary):
    soup = _todo_html(daily_summary, ["<b>x</b>"])
    assert one(soup, id="day-todo").find("b") is None


def test_no_todo_list_without_items(daily_summary):
    assert _todo_html(daily_summary, []).find(id="day-todo") is None


def test_todo_css_stacks_the_list_in_the_agenda_column():
    from pathlib import Path

    css = (Path(__file__).parent.parent / "views" / "html" / "simplified.css").read_text()
    block = css[css.index("#day-todo {"):]
    block = block[: block.index("}")]
    assert "position: absolute" not in block
    assert "border-top" in block



def test_todo_list_has_a_heading_above_the_items(daily_summary):
    todo = one(_todo_html(daily_summary, ["Buy milk"]), id="day-todo")
    heading = todo.find(id="day-todo-heading")
    assert heading.get_text() == "To remember"
    assert heading.find_next_sibling().name == "ul"
