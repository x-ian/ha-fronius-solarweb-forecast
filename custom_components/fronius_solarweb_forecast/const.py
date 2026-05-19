"""Constants for the Fronius SolarWeb Forecast integration."""

DOMAIN = "fronius_solarweb_forecast"

CONF_MAIL = "mail"
CONF_PASSWORD = "password"
CONF_PV_ID = "solarweb_pv_id"
CONF_ACCESS_KEY_ID = "access_key_id"
CONF_ACCESS_KEY_VALUE = "access_key_value"

API_BASE_URL = "https://swqapi.solarweb.com"

CONF_UPDATE_INTERVAL = "update_interval_minutes"
DEFAULT_UPDATE_INTERVAL = 60
MIN_UPDATE_INTERVAL = 5
MAX_UPDATE_INTERVAL = 1440

CONF_PAUSE_AT_NIGHT = "pause_at_night"
DEFAULT_PAUSE_AT_NIGHT = False
