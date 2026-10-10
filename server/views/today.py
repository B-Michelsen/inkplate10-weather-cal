import datetime as dt
from gcal.events import events_on

from .simplified import SimplifiedPage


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
        super().template(
            map_url=self.picture_url(kwargs),
            events=events_on(kwargs.get("calendar_events", []), today.date()),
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
