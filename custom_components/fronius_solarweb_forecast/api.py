"""Fronius SolarWeb Forecast API Client."""

import asyncio
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
import json
import logging

from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.util import dt as dt_util

from .const import API_BASE_URL

_LOGGER = logging.getLogger(__package__)


@dataclass(frozen=True)
class ForecastPoint:
    """A single forecast interval (typically 15 minutes)."""

    start: datetime
    duration: timedelta
    wh: float

    @property
    def end(self) -> datetime:
        """End timestamp of the interval (exclusive)."""
        return self.start + self.duration

    @property
    def power_w(self) -> float:
        """Average power across the interval, in W."""
        hours = self.duration.total_seconds() / 3600
        return self.wh / hours if hours else 0.0


@dataclass
class ForecastData:
    """Aggregated forecast result: totals plus the raw 15-minute series."""

    today: float | None = None
    today_remaining: float | None = None
    tomorrow: float | None = None
    in_2_days: float | None = None
    series: list[ForecastPoint] = field(default_factory=list)


class SolarWebApiError(Exception):
    """Base exception for SolarWeb API errors."""


class SolarWebAuthError(SolarWebApiError):
    """Authentication failed."""


class SolarWebForecastApiClient:
    """API client for the Fronius SolarWeb Forecast cloud service."""

    def __init__(
        self,
        hass: HomeAssistant,
        mail: str,
        password: str,
        pv_id: str,
        access_key_id: str,
        access_key_value: str,
    ) -> None:
        """Initialize the API client."""
        self._hass = hass
        self._mail = mail
        self._password = password
        self._pv_id = pv_id
        self._access_key_id = access_key_id
        self._access_key_value = access_key_value
        self._session = async_get_clientsession(hass)

    def _base_headers(self) -> dict[str, str]:
        return {
            "AccessKeyId": self._access_key_id,
            "AccessKeyValue": self._access_key_value,
            "Content-Type": "application/json",
        }

    async def async_get_token(self) -> str:
        """Authenticate and return a JWT token."""
        url = f"{API_BASE_URL}/iam/jwt"
        payload = json.dumps({"userId": self._mail, "password": self._password})
        response = await self._session.post(url, headers=self._base_headers(), data=payload)
        if response.status == 401:
            raise SolarWebAuthError(f"Authentication failed ({response.status})")
        if response.status != 200:
            text = await response.text()
            raise SolarWebApiError(f"Token request failed ({response.status}): {text}")
        data = await response.json()
        token: str = data.get("jwtToken", "")
        if not token:
            raise SolarWebApiError("No jwtToken in authentication response")
        return token

    async def _async_fetch_window(
        self, token: str, date_from: datetime, date_to: datetime
    ) -> list[ForecastPoint]:
        """Fetch a window of raw 15-minute forecast points."""
        headers = {**self._base_headers(), "Authorization": f"Bearer {token}"}
        url = (
            f"{API_BASE_URL}/pvsystems/{self._pv_id}/weather/energyforecast"
            f"?from={date_from.strftime('%Y-%m-%dT%H:%M:%SZ')}"
            f"&to={date_to.strftime('%Y-%m-%dT%H:%M:%SZ')}"
            f"&timezone=local"
        )
        try:
            response = await self._session.get(url, headers=headers)
            response.raise_for_status()
            data = await response.json()
        except Exception as err:  # noqa: BLE001
            _LOGGER.error("Failed to fetch forecast window %s – %s: %s", date_from, date_to, err)
            return []

        points: list[ForecastPoint] = []
        hass_tz = dt_util.now().tzinfo
        for entry in data.get("data", []):
            ts_raw = entry.get("logDateTime")
            duration_s = int(entry.get("logDuration", 900))
            channels = entry.get("channels") or []
            if not ts_raw or not channels:
                continue
            ts = dt_util.parse_datetime(ts_raw)
            if ts is None:
                continue
            if ts.tzinfo is None:
                ts = ts.replace(tzinfo=hass_tz)
            ts = ts.astimezone(UTC)
            value = float(channels[0].get("value", 0.0))
            points.append(ForecastPoint(start=ts, duration=timedelta(seconds=duration_s), wh=value))
        points.sort(key=lambda p: p.start)
        return points

    async def async_get_forecast(self) -> ForecastData:
        """Fetch three 24h windows (today, tomorrow, in 2 days) and merge them."""
        token = await self.async_get_token()

        now_local = dt_util.now()
        start_today_local = now_local.replace(hour=0, minute=0, second=0, microsecond=0)
        now_utc = dt_util.utcnow()

        windows: list[tuple[datetime, datetime]] = []
        for day_offset in range(3):
            day_start_local = start_today_local + timedelta(days=day_offset)
            day_end_local = day_start_local + timedelta(days=1) - timedelta(seconds=1)
            windows.append(
                (day_start_local.astimezone(UTC), day_end_local.astimezone(UTC))
            )

        results = await asyncio.gather(
            *(self._async_fetch_window(token, w_from, w_to) for w_from, w_to in windows)
        )
        today_points, tomorrow_points, in_2_days_points = results
        all_points = sorted(
            (*today_points, *tomorrow_points, *in_2_days_points), key=lambda p: p.start
        )

        def _kwh(points: list[ForecastPoint]) -> float | None:
            if not points:
                return None
            return round(sum(p.wh for p in points) / 1000, 2)

        today_remaining = [p for p in today_points if p.end > now_utc]

        return ForecastData(
            today=_kwh(today_points),
            today_remaining=_kwh(today_remaining),
            tomorrow=_kwh(tomorrow_points),
            in_2_days=_kwh(in_2_days_points),
            series=all_points,
        )

    async def async_test_connection(self) -> bool:
        """Test credentials by fetching a JWT token."""
        try:
            await self.async_get_token()
            return True
        except (SolarWebAuthError, SolarWebApiError):
            return False
