"""The Fronius SolarWeb Forecast integration."""

from __future__ import annotations

import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant

from .api import SolarWebForecastApiClient
from .const import (
    CONF_ACCESS_KEY_ID,
    CONF_ACCESS_KEY_VALUE,
    CONF_MAIL,
    CONF_PASSWORD,
    CONF_PAUSE_AT_NIGHT,
    CONF_PV_ID,
    CONF_UPDATE_INTERVAL,
    DEFAULT_PAUSE_AT_NIGHT,
    DEFAULT_UPDATE_INTERVAL,
    DOMAIN,
)
from .coordinator import SolarWebForecastCoordinator

_LOGGER = logging.getLogger(__name__)

_PLATFORMS: list[Platform] = [Platform.SENSOR]


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up Fronius SolarWeb Forecast from a config entry."""
    hass.data.setdefault(DOMAIN, {})

    api_client = SolarWebForecastApiClient(
        hass=hass,
        mail=entry.data[CONF_MAIL],
        password=entry.data[CONF_PASSWORD],
        pv_id=entry.data[CONF_PV_ID],
        access_key_id=entry.data[CONF_ACCESS_KEY_ID],
        access_key_value=entry.data[CONF_ACCESS_KEY_VALUE],
    )

    update_interval = entry.options.get(CONF_UPDATE_INTERVAL, DEFAULT_UPDATE_INTERVAL)
    pause_at_night = entry.options.get(CONF_PAUSE_AT_NIGHT, DEFAULT_PAUSE_AT_NIGHT)
    coordinator = SolarWebForecastCoordinator(
        hass,
        api_client,
        "Fronius SolarWeb Forecast",
        update_interval,
        pause_at_night,
    )
    await coordinator.async_config_entry_first_refresh()

    hass.data[DOMAIN][entry.entry_id] = coordinator

    entry.async_on_unload(entry.add_update_listener(_async_update_listener))
    await hass.config_entries.async_forward_entry_setups(entry, _PLATFORMS)
    return True


async def _async_update_listener(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Reload the entry when options change so a new poll interval takes effect."""
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a config entry."""
    unloaded = await hass.config_entries.async_unload_platforms(entry, _PLATFORMS)
    if unloaded:
        hass.data[DOMAIN].pop(entry.entry_id, None)
    return unloaded
