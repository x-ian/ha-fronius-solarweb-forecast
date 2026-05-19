"""DataUpdateCoordinator for Fronius SolarWeb Forecast."""

from datetime import UTC, datetime, timedelta
import logging

from homeassistant.components.recorder.models import StatisticData, StatisticMeanType, StatisticMetaData
from homeassistant.components.recorder.statistics import async_add_external_statistics, get_last_statistics
from homeassistant.const import UnitOfEnergy
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.recorder import get_instance
from homeassistant.helpers.sun import is_up
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .api import ForecastData, ForecastPoint, SolarWebApiError, SolarWebAuthError, SolarWebForecastApiClient
from .const import DEFAULT_PAUSE_AT_NIGHT, DEFAULT_UPDATE_INTERVAL, DOMAIN

_LOGGER = logging.getLogger(__package__)

STATISTIC_ID_ENERGY = f"{DOMAIN}:energy_forecast"
FORECAST_ATTR_HOURS = 48


class SolarWebForecastCoordinator(DataUpdateCoordinator[ForecastData]):
    """Coordinator for fetching Fronius SolarWeb forecast data."""

    def __init__(
        self,
        hass: HomeAssistant,
        api_client: SolarWebForecastApiClient,
        device_name: str,
        update_interval_minutes: int = DEFAULT_UPDATE_INTERVAL,
        pause_at_night: bool = DEFAULT_PAUSE_AT_NIGHT,
    ) -> None:
        """Initialize the coordinator."""
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=timedelta(minutes=update_interval_minutes),
        )
        self.api = api_client
        self._device_name = device_name
        self._pause_at_night = pause_at_night

    async def _async_update_data(self) -> ForecastData:
        """Fetch all forecast data from the SolarWeb API."""
        if self._pause_at_night and self.data is not None and not is_up(self.hass):
            _LOGGER.debug("Sun below horizon — skipping SolarWeb forecast poll")
            return self.data

        try:
            data = await self.api.async_get_forecast()
        except SolarWebAuthError as err:
            raise ConfigEntryAuthFailed from err
        except SolarWebApiError as err:
            raise UpdateFailed(f"SolarWeb API error: {err}") from err

        if data.series:
            await self._async_write_statistics(data.series)
        return data

    def future_series(self, hours: int = FORECAST_ATTR_HOURS) -> list[ForecastPoint]:
        """Return forecast points covering the next `hours` from now."""
        if not self.data or not self.data.series:
            return []
        now = dt_util.utcnow()
        cutoff = now + timedelta(hours=hours)
        return [p for p in self.data.series if p.end > now and p.start < cutoff]

    def current_point(self) -> ForecastPoint | None:
        """Return the forecast point that contains the current time."""
        if not self.data or not self.data.series:
            return None
        now = dt_util.utcnow()
        for p in self.data.series:
            if p.start <= now < p.end:
                return p
        return None

    def wh_hours(self) -> dict[str, float]:
        """Hourly Wh aggregation in the format expected by async_get_solar_forecast."""
        if not self.data or not self.data.series:
            return {}
        buckets: dict[datetime, float] = {}
        for p in self.data.series:
            bucket = p.start.replace(minute=0, second=0, microsecond=0)
            buckets[bucket] = buckets.get(bucket, 0.0) + p.wh
        return {bucket.isoformat(): round(wh, 3) for bucket, wh in sorted(buckets.items())}

    async def _async_write_statistics(self, points: list[ForecastPoint]) -> None:
        """Append/refresh hourly forecast energy in long-term statistics."""
        buckets: dict[datetime, float] = {}
        for p in points:
            bucket = p.start.replace(minute=0, second=0, microsecond=0)
            buckets[bucket] = buckets.get(bucket, 0.0) + p.wh
        if not buckets:
            return

        recorder = get_instance(self.hass)
        last = await recorder.async_add_executor_job(
            get_last_statistics, self.hass, 1, STATISTIC_ID_ENERGY, True, {"sum"}
        )
        last_sum = 0.0
        last_start: datetime | None = None
        entries = last.get(STATISTIC_ID_ENERGY) if last else None
        if entries:
            entry = entries[0]
            last_sum = float(entry.get("sum") or 0.0)
            last_start = _parse_stat_start(entry.get("start") or entry.get("end"))

        running = last_sum
        stats: list[StatisticData] = []
        for hour_start in sorted(buckets):
            if last_start is not None and hour_start <= last_start:
                continue
            running += buckets[hour_start] / 1000
            stats.append(StatisticData(start=hour_start, sum=round(running, 3)))

        if not stats:
            return

        metadata: StatisticMetaData = {
            "mean_type": StatisticMeanType.NONE,
            "has_sum": True,
            "name": f"{self._device_name} Energy Forecast",
            "source": DOMAIN,
            "statistic_id": STATISTIC_ID_ENERGY,
            "unit_class": None,
            "unit_of_measurement": UnitOfEnergy.KILO_WATT_HOUR,
        }
        async_add_external_statistics(self.hass, metadata, stats)


def _parse_stat_start(value: object) -> datetime | None:
    """Parse the 'start' field from a recorder statistic entry, robust across HA versions."""
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=UTC)
    if isinstance(value, (int, float)):
        ts = value / 1000 if value > 1e12 else value
        return dt_util.utc_from_timestamp(ts)
    if isinstance(value, str):
        return dt_util.parse_datetime(value)
    return None
