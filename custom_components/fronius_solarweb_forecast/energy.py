"""Energy platform — provides PV forecast data to the HA Energy Dashboard."""

from homeassistant.core import HomeAssistant

from .const import DOMAIN
from .coordinator import SolarWebForecastCoordinator


async def async_get_solar_forecast(
    hass: HomeAssistant, config_entry_id: str
) -> dict[str, dict[str, float]] | None:
    """Return the PV energy forecast as hourly Wh buckets for the Energy Dashboard."""
    coordinator: SolarWebForecastCoordinator | None = (
        hass.data.get(DOMAIN, {}).get(config_entry_id)
    )
    if coordinator is None:
        return None
    return {"wh_hours": coordinator.wh_hours()}
