from html import escape

from airium import Airium
from .page import Page


class SimplifiedPage(Page):
    def __init__(self, *geometry, max_events=5, max_upcoming=4, max_todos=6, **kwargs):
        self.max_events = max_events
        self.max_upcoming = max_upcoming
        self.max_todos = max_todos
        super().__init__("simplified", *geometry, **kwargs)

    def template(self, **kwargs):
        self.airium = Airium()
        a = self.airium

        map_url = kwargs["map_url"]
        forecast = kwargs["forecast"]
        events = kwargs.get("events", [])
        upcoming = kwargs.get("upcoming", [])
        todo_items = kwargs.get("todo_items", [])
        hours = kwargs.get("hours", [])
        body_class = "bg-container weather-on-top" if kwargs.get("weather_on_top") else "bg-container"

        forecast_dt = forecast["dt"]
        temp_unit = forecast["temperature"]["unit"]
        temp_min = forecast["temperature"].get("min")
        temp_max = forecast["temperature"]["max"]
        rain_prob = forecast["rain_probability"]
        day_phrase = forecast.get("day_phrase")
        date_phrase = forecast.get("date_phrase")

        self.log.info("Rendering %s page for %s", self.name, forecast_dt.date())

        if date_phrase is None:
            date_phrase = self.words.date_long(forecast_dt)

        a("<!DOCTYPE html>")
        with a.html(lang="en"):
            with a.head():
                a.meta(charset="utf-8")
                a.meta(name="viewport", content="width=device-width, initial-scale=1")
                a.title(_t=self.words["title_today"])
                a.link(rel="stylesheet", href="styles.css")
                a.link(rel="stylesheet", href="simplified.css")

            with a.body(style=self.layout_css_variables() + self.picture_css_variables()):
                with a.div(klass="inner-canvas-outer"):
                    with a.div(klass="inner-canvas"):
                        with a.div(klass="inner-canvas-content"):
                            # ── Map ──────────────────────────────────────────────────
                            with a.div(id="day-map-wrapper"):
                                a.img(src=forecast["icon"], id="day-icon-bg")
                                with a.div(id="map-container", **{"data-picture": "main"}):
                                    a.img(src=map_url, id="map")

                            # ── Content section ───────────────────────────────────────
                            with a.div(id="day-body", klass=body_class):

                                # ── Hero: icon → date → temperature → phrase ──
                                with a.div(id="day-hero"):
                                    a.img(src=forecast["icon"], id="day-icon")
                                    a.p(id="day-date", _t=date_phrase)
                                    with a.p(id="day-temp-main"):
                                        if temp_min is not None:
                                            a.span(id="day-temp-lo", _t=f"{temp_min}°")
                                        a.span(id="day-temp-hi", _t=f"{temp_max}{temp_unit}")
                                    if day_phrase:
                                        a.p(id="day-phrase", _t=day_phrase)
                                    with a.p(id="day-rain-prob"):
                                        a.img(src="icon/raindrops.png", klass="day-rain-prob-icon")
                                        a.span(_t=self.words.rain(rain_prob))

                                if events or upcoming or todo_items:
                                    with a.div(id="day-agenda"):
                                        if events:
                                            self._events_list(a, events, kwargs.get("events_heading", "heading_today"))
                                        if upcoming:
                                            self._upcoming_list(a, upcoming)
                                        if todo_items:
                                            self._todo_list(a, todo_items)

                                if hours:
                                    self._hours_row(a, hours)

    def _hours_row(self, a, hours):
        with a.ol(id="day-hours", style=f"--hour-columns:{len(hours)};"):
            for hour in hours:
                with a.li(klass="day-hour"):
                    a.span(klass="hour-time", _t=self.words.hour(hour["dt"]))
                    a.img(src=hour["icon"], klass="hour-icon")
                    a.span(klass="hour-temp", _t=f"{hour['temperature']['value']}°")
                    a.span(klass="hour-rain", _t=self.words.percent(hour["rain_probability"]))

    def _events_list(self, a, events, heading):
        shown = events[: self.max_events]
        a.h2(id="day-events-heading", klass="day-heading", _t=self.words[heading])
        with a.ul(id="day-events"):
            for event in shown:
                with a.li(klass="day-event"):
                    time_text = self.words["all_day"] if event["all_day"] else self.words.clock(event["start"])
                    a.span(klass="event-time", _t=time_text)
                    a.span(klass="event-title", _t=escape(event["summary"]))
                    if event["multi_day"]:
                        end = event["end"]
                        a.span(klass="event-until", _t=self.words.until(end))
            if len(events) > len(shown):
                a.li(id="day-events-more", _t=self.words.more(len(events) - len(shown)))

    def _upcoming_list(self, a, upcoming):
        shown = upcoming[: self.max_upcoming]
        a.h2(id="day-upcoming-heading", klass="day-heading", _t=self.words["heading_upcoming"])
        with a.ul(id="day-upcoming"):
            for event in shown:
                start = event["start"]
                with a.li(klass="day-event"):
                    a.span(klass="event-time", _t=f"{self.words.weekday_short(start)} {start.day}")
                    a.span(klass="event-title", _t=escape(event["summary"]))
                    if not event["all_day"]:
                        a.span(klass="event-at", _t=self.words.clock(start))
            if len(upcoming) > len(shown):
                a.li(id="day-upcoming-more", _t=self.words.more(len(upcoming) - len(shown)))

    def _todo_list(self, a, items):
        shown = items[: self.max_todos]
        with a.div(id="day-todo"):
            a.h2(id="day-todo-heading", klass="day-heading", _t=self.words["heading_todo"])
            with a.ul(id="day-todo-items"):
                for item in shown:
                    a.li(klass="todo-item", _t=escape(item))
                if len(items) > len(shown):
                    a.li(id="day-todo-more", _t=self.words.more(len(items) - len(shown)))
