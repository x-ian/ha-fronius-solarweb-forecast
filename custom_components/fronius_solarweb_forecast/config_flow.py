"""Config flow for the Fronius SolarWeb Forecast integration."""

from __future__ import annotations

import logging
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError

from .api import SolarWebAuthError, SolarWebForecastApiClient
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
    MAX_UPDATE_INTERVAL,
    MIN_UPDATE_INTERVAL,
)

_LOGGER = logging.getLogger(__name__)

STEP_USER_DATA_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_MAIL): str,
        vol.Required(CONF_PASSWORD): str,
        vol.Required(CONF_PV_ID): str,
        vol.Required(CONF_ACCESS_KEY_ID): str,
        vol.Required(CONF_ACCESS_KEY_VALUE): str,
        vol.Required(
            CONF_UPDATE_INTERVAL, default=DEFAULT_UPDATE_INTERVAL
        ): vol.All(
            vol.Coerce(int),
            vol.Range(min=MIN_UPDATE_INTERVAL, max=MAX_UPDATE_INTERVAL),
        ),
        vol.Required(
            CONF_PAUSE_AT_NIGHT, default=DEFAULT_PAUSE_AT_NIGHT
        ): bool,
    }
)


async def validate_input(hass: HomeAssistant, data: dict[str, Any]) -> str:
    """Validate credentials by authenticating with SolarWeb; return a config entry title."""
    client = SolarWebForecastApiClient(
        hass=hass,
        mail=data[CONF_MAIL],
        password=data[CONF_PASSWORD],
        pv_id=data[CONF_PV_ID],
        access_key_id=data[CONF_ACCESS_KEY_ID],
        access_key_value=data[CONF_ACCESS_KEY_VALUE],
    )
    try:
        await client.async_get_token()
    except SolarWebAuthError as err:
        raise InvalidAuth from err
    except Exception as err:
        raise CannotConnect from err
    return f"Fronius SolarWeb ({data[CONF_PV_ID]})"


class FroniusSolarWebForecastConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Fronius SolarWeb Forecast."""

    VERSION = 1
    MINOR_VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle the initial setup step."""
        errors: dict[str, str] = {}
        if user_input is not None:
            try:
                title = await validate_input(self.hass, user_input)
            except InvalidAuth:
                errors["base"] = "invalid_auth"
            except CannotConnect:
                errors["base"] = "cannot_connect"
            except Exception:
                _LOGGER.exception("Unexpected exception during config flow")
                errors["base"] = "unknown"
            else:
                await self.async_set_unique_id(user_input[CONF_PV_ID])
                self._abort_if_unique_id_configured()
                interval = user_input.pop(CONF_UPDATE_INTERVAL, DEFAULT_UPDATE_INTERVAL)
                pause_at_night = user_input.pop(
                    CONF_PAUSE_AT_NIGHT, DEFAULT_PAUSE_AT_NIGHT
                )
                return self.async_create_entry(
                    title=title,
                    data=user_input,
                    options={
                        CONF_UPDATE_INTERVAL: interval,
                        CONF_PAUSE_AT_NIGHT: pause_at_night,
                    },
                )

        return self.async_show_form(
            step_id="user",
            data_schema=STEP_USER_DATA_SCHEMA,
            errors=errors,
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Re-enter credentials and poll interval for an existing entry."""
        entry = self._get_reconfigure_entry()
        errors: dict[str, str] = {}

        if user_input is not None:
            try:
                await validate_input(self.hass, user_input)
            except InvalidAuth:
                errors["base"] = "invalid_auth"
            except CannotConnect:
                errors["base"] = "cannot_connect"
            except Exception:
                _LOGGER.exception("Unexpected exception during reconfigure")
                errors["base"] = "unknown"
            else:
                await self.async_set_unique_id(user_input[CONF_PV_ID])
                self._abort_if_unique_id_mismatch(reason="another_pv_system")
                interval = user_input.pop(CONF_UPDATE_INTERVAL, DEFAULT_UPDATE_INTERVAL)
                pause_at_night = user_input.pop(
                    CONF_PAUSE_AT_NIGHT, DEFAULT_PAUSE_AT_NIGHT
                )
                return self.async_update_reload_and_abort(
                    entry,
                    data=user_input,
                    options={
                        **entry.options,
                        CONF_UPDATE_INTERVAL: interval,
                        CONF_PAUSE_AT_NIGHT: pause_at_night,
                    },
                )

        suggested = {
            CONF_MAIL: entry.data.get(CONF_MAIL),
            CONF_PASSWORD: entry.data.get(CONF_PASSWORD),
            CONF_PV_ID: entry.data.get(CONF_PV_ID),
            CONF_ACCESS_KEY_ID: entry.data.get(CONF_ACCESS_KEY_ID),
            CONF_ACCESS_KEY_VALUE: entry.data.get(CONF_ACCESS_KEY_VALUE),
            CONF_UPDATE_INTERVAL: entry.options.get(
                CONF_UPDATE_INTERVAL, DEFAULT_UPDATE_INTERVAL
            ),
            CONF_PAUSE_AT_NIGHT: entry.options.get(
                CONF_PAUSE_AT_NIGHT, DEFAULT_PAUSE_AT_NIGHT
            ),
        }
        return self.async_show_form(
            step_id="reconfigure",
            data_schema=self.add_suggested_values_to_schema(
                STEP_USER_DATA_SCHEMA, suggested
            ),
            errors=errors,
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        """Return the options flow handler."""
        return FroniusSolarWebForecastOptionsFlow()


class FroniusSolarWebForecastOptionsFlow(OptionsFlow):
    """Options flow — lets the user change the poll interval after initial setup."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Manage integration options."""
        if user_input is not None:
            return self.async_create_entry(title="", data=user_input)

        current_interval = self.config_entry.options.get(
            CONF_UPDATE_INTERVAL, DEFAULT_UPDATE_INTERVAL
        )
        current_pause = self.config_entry.options.get(
            CONF_PAUSE_AT_NIGHT, DEFAULT_PAUSE_AT_NIGHT
        )
        schema = vol.Schema(
            {
                vol.Required(
                    CONF_UPDATE_INTERVAL, default=current_interval
                ): vol.All(
                    vol.Coerce(int),
                    vol.Range(min=MIN_UPDATE_INTERVAL, max=MAX_UPDATE_INTERVAL),
                ),
                vol.Required(CONF_PAUSE_AT_NIGHT, default=current_pause): bool,
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema)


class CannotConnect(HomeAssistantError):
    """Cannot connect to the SolarWeb API."""


class InvalidAuth(HomeAssistantError):
    """Invalid credentials."""
