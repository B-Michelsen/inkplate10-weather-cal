"""Every page is drawn on the panel turned sideways (width > height)."""
from pathlib import Path

import pytest
from bs4 import BeautifulSoup

from tests.html import attr, one
from views.current import CurrentPage
from views.daily import DailyPage
from views.hourly import HourlyPage
from views.page import landscape_geometry
from views.today import TodayPage
from views.tomorrow import TomorrowPage
from weather.mock.mock import MockWeatherService

HTML_DIR = Path(__file__).parent.parent / "views" / "html"
PORTRAIT = (825, 1200, 825, 1200, "center", "center")
PAGES = (TodayPage, CurrentPage, TomorrowPage, HourlyPage, DailyPage)


def css(name):
    return (HTML_DIR / name).read_text()


@pytest.fixture(scope="module")
def datasets():
    weather = MockWeatherService(metric=True)
    data = {name: fetch() for name, fetch in weather.datasets().items()}
    data["map_url"] = "https://example.test/staticmap"
    data["calendar_events"] = []
    data["todo_items"] = []
    return data


@pytest.mark.parametrize("cls", PAGES)
def test_page_declares_a_landscape_canvas(cls, datasets):
    page = cls(*landscape_geometry(*PORTRAIT))
    page.template(**{key: datasets[key] for key in cls.requires})
    style = attr(one(BeautifulSoup(str(page.airium), "html.parser"), "body"), "style")
    assert "--outer-width:1200px" in style
    assert "--outer-height:825px" in style


def test_landscape_geometry_swaps_width_and_height_and_keeps_alignment():
    assert landscape_geometry(825, 1200, 800, 1100, "left", "top") == (
        1200, 825, 1100, 800, "left", "top")


def test_simplified_pages_put_the_map_behind_the_text_as_a_watermark():
    sheet = css("simplified.css")
    assert "height: 100vh" in sheet
    assert "opacity" in sheet
    assert "object-fit: cover" in sheet


def test_simplified_pages_lay_hero_and_agenda_side_by_side():
    sheet = css("simplified.css")
    assert "#day-body" in sheet
    assert "display: flex" in sheet
    assert "#day-agenda" in sheet


def test_simplified_pages_load_no_separate_today_stylesheet(datasets):
    page = TodayPage(*landscape_geometry(*PORTRAIT))
    page.template(**{key: datasets[key] for key in TodayPage.requires})
    soup = BeautifulSoup(str(page.airium), "html.parser")
    assert "today.css" not in [link["href"] for link in soup.find_all("link")]


def test_detailed_pages_use_a_slim_banner_above_the_table_and_a_map_watermark():
    sheet = css("detailed.css")
    assert "--banner-height" in sheet
    assert "opacity" in sheet
    assert "object-fit: cover" in sheet


@pytest.mark.parametrize("name, selector", [("hourly.css", "#bottom-banner"), ("daily.css", "#daily-body")])
def test_tables_fill_the_page_below_the_banner(name, selector):
    sheet = css(name)
    assert "calc(100% - var(--banner-height))" in sheet
    assert selector in sheet


def test_detailed_pages_leave_the_panels_version_and_battery_strip_clear():
    sheet = css("detailed.css")
    assert "--status-strip" in sheet
    banner = sheet[sheet.index("#top-banner {"):].split("}")[0]
    assert "margin-top: var(--status-strip)" in banner
    root = sheet[sheet.index(":root"):].split("}")[0]
    assert "--banner-height: calc(var(--banner-content-height) + var(--status-strip))" in root
