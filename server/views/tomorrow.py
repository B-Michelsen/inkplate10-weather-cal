import datetime as dt

from epd_server.page import SkipPage

from gcal.events import events_on

from .simplified import SimplifiedPage


FIRST_HOUR = 6


class TomorrowPage(SimplifiedPage):
    requires = ("map_url", "daily_forecasts", "tomorrow_hourly_forecasts",
                "calendar_events")

    def __init__(self, *geometry, **kwargs):
        super().__init__(*geometry, **kwargs)
        self.name = "tomorrow"

    @staticmethod
    def pick_tomorrow(daily_forecasts, today=None):
        """Return tomorrow's entry from a 5-day forecast, or None."""
        today = today if today is not None else dt.date.today()
        tomorrow = today + dt.timedelta(days=1)
        return next((f for f in daily_forecasts if f["dt"].date() == tomorrow), None)

    def template(self, **kwargs):
        forecast = kwargs.get("tomorrow_forecast")
        if forecast is None:
            forecast = self.pick_tomorrow(kwargs["daily_forecasts"])
        if forecast is None:
            raise SkipPage("no forecast entry for tomorrow in daily_forecasts")
        day = forecast["dt"].date()
        super().template(
            weather_on_top=True,
            hours=[h for h in kwargs.get("tomorrow_hourly_forecasts", [])
                   if h["dt"].date() == day and h["dt"].hour >= FIRST_HOUR],
            map_url=self.picture_url(kwargs),
            forecast=forecast,
            events=events_on(kwargs.get("calendar_events", []), day),
            events_heading="heading_tomorrow",
        )
