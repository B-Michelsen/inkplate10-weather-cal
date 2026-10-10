import datetime as dt
from gcal.events import events_on, upcoming_events

from .simplified import SimplifiedPage


def landscape_geometry(width, height, inner_width, inner_height, align_x, align_y):
    """Turn a portrait page geometry into the same panel sideways."""
    return height, width, inner_height, inner_width, align_x, align_y


class TodayPage(SimplifiedPage):
    requires = ("map_url", "daily_summary", "calendar_events")

    def __init__(self, *geometry, **kwargs):
        super().__init__(*geometry, **kwargs)
        self.name = "today"

    stylesheets = ("today.css",)

    def template(self, **kwargs):
        ds = kwargs["daily_summary"]
        temp = ds["temperature"]

        today = dt.datetime.now()
        calendar_events = kwargs.get("calendar_events", [])
        super().template(
            map_url=self.picture_url(kwargs),
            events=events_on(calendar_events, today.date()),
            upcoming=upcoming_events(calendar_events, today.date()),
            forecast={
                "dt": today,
                "icon": ds["icon"],
                "temperature": {
                    "unit": temp["unit"],
                    "min": temp.get("min"),
                    "max": temp["max"],
                },
                "rain_probability": ds.get("rain_probability", 0),
                "day_phrase": ds.get("day_phrase"),
            },
        )
