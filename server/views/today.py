import datetime as dt
from gcal.events import events_on, upcoming_events

from .simplified import SimplifiedPage


class TodayPage(SimplifiedPage):
    requires = ("map_url", "daily_summary", "calendar_events", "todo_items")

    def __init__(self, *geometry, **kwargs):
        super().__init__(*geometry, **kwargs)
        self.name = "today"


    def template(self, **kwargs):
        ds = kwargs["daily_summary"]
        temp = ds["temperature"]

        today = dt.datetime.now()
        calendar_events = kwargs.get("calendar_events", [])
        super().template(
            map_url=self.picture_url(kwargs),
            events=events_on(calendar_events, today.date()),
            upcoming=upcoming_events(calendar_events, today.date()),
            todo_items=kwargs.get("todo_items", []),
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
