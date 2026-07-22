"""Business logic /forecast — CÒN LÀ MOCK (không cần repository)."""

from ... import data


class ForecastService:
    def forecast(self) -> dict:
        return {"hourly": data.FORECAST, "peak_hour": "13:00", "is_mock": True}
