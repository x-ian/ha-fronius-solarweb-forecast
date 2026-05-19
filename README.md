# Fronius SolarWeb Forecast — Home Assistant Integration

[![GitHub Release][releases-shield]][releases]
[![License][license-shield]](LICENSE)
[![hacs][hacsbadge]][hacs]

A Home Assistant custom integration that pulls PV energy forecasts from the **Fronius SolarWeb** cloud API and exposes them as sensors and Energy Dashboard data.

Note: It requires access to the Web API, which is typically only available for commercial customers. https://www.fronius.com/de/solarenergie/solarloesungen/energiemanagement/solarweb-query-api

## What does it do?

Fronius SolarWeb provides a REST API that returns 15-minute interval energy forecasts for your registered PV system. This integration:

- Authenticates with the SolarWeb API using your account credentials and an API access key
- Fetches three days of forecast data (today, tomorrow, day after tomorrow) on a configurable schedule
- Exposes daily forecast totals and the current-interval power/energy as Home Assistant sensors
- Writes hourly forecast energy as long-term statistics so the **Energy Dashboard** can display a solar forecast curve
- Feeds the `energy` platform (`async_get_solar_forecast`) so HA's built-in solar forecast feature works out of the box

## Features

- Daily forecast totals for today, today remaining, tomorrow, and the day after tomorrow
- Current-interval power (W) and energy (Wh) sensors with a 48-hour rolling forecast in their `forecast` attribute
- Long-term statistics written to HA Recorder (`fronius_solarweb_forecast:energy_forecast`)
- Energy Dashboard integration via the `energy` platform
- Configurable poll interval (5–1440 minutes, default 60)
- Reconfigure flow to update credentials or poll interval without removing the integration

## Sensors

| Entity | Unit | Description |
| --- | --- | --- |
| `sensor.<pv_id>_today` | kWh | Forecasted solar yield for today |
| `sensor.<pv_id>_today_remaining` | kWh | Remaining forecast for the rest of today |
| `sensor.<pv_id>_tomorrow` | kWh | Forecasted solar yield for tomorrow |
| `sensor.<pv_id>_in_2_days` | kWh | Forecasted solar yield for the day after tomorrow |
| `sensor.<pv_id>_power_forecast` | W | Average power for the current 15-minute interval; `forecast` attribute contains the next 48 hours |
| `sensor.<pv_id>_energy_forecast` | Wh | Energy for the current 15-minute interval; `forecast` attribute contains the next 48 hours |

## Prerequisites

- A [Fronius SolarWeb](https://www.solarweb.com) account with your PV system registered
- An API access key created in the [SolarWeb developer portal](https://swqapi.solarweb.com)
- Home Assistant 2025.7.0 or newer

## Installation

### Via HACS (Recommended) - NOT YET

1. In HACS → Integrations → three-dot menu → **Custom repositories**
2. Add this repository URL and set category to **Integration**
3. Find **Fronius SolarWeb Forecast** and click **Download**
4. Restart Home Assistant

### Manual

1. Copy `custom_components/fronius_solarweb_forecast/` into your HA `custom_components/` directory
2. Restart Home Assistant

## Configuration

1. **Settings → Devices & Services → + Add Integration → Fronius SolarWeb Forecast**
2. Enter:
   - **Email address** — your SolarWeb account email
   - **Password** — your SolarWeb account password
   - **PV System ID** — the UUID from the SolarWeb portal URL (e.g. `https://www.solarweb.com/ActualData/GetCompareData?pvSystemId=<uuid>`)
   - **Access Key ID** — API access key ID from the SolarWeb developer portal
   - **Access Key Value** — API access key value from the SolarWeb developer portal
   - **Poll interval (minutes)** — how often to fetch the forecast (default 60, range 5–1440)

The integration validates credentials before saving. The poll interval can be changed later via **Configure** without re-entering credentials.

## Energy Dashboard

The integration automatically registers with the Energy Dashboard's solar forecast feature. To enable:

1. Go to **Settings → Dashboards → Energy**
2. Under **Solar panels**, click **Add solar production** and select your PV system
3. Under **Solar production forecast**, click **Add forecast** and select **Fronius SolarWeb Forecast**

Long-term statistics (`fronius_solarweb_forecast:energy_forecast`) are also written so you can view historical forecast data in the Energy Dashboard timeline.

## Troubleshooting

### Authentication fails at setup

- Verify your email and password are correct for `www.solarweb.com`
- Check that your Access Key ID and Access Key Value are active in the SolarWeb developer portal
- Confirm your account has access to the PV System ID you entered

### Entities show "Unavailable"

- Check that the SolarWeb API is reachable from your HA host
- Enable debug logging and inspect `config/home-assistant.log`:

```yaml
logger:
  default: warning
  logs:
    custom_components.fronius_solarweb_forecast: debug
```

### Forecast data looks wrong

- The forecast is based on SolarWeb's cloud model — accuracy depends on Fronius's service
- The poll interval controls how fresh the data is; reduce it if you need more frequent updates

## Development

```bash
# Start local Home Assistant for testing
./script/develop

# Validate (type-check + lint + spell)
script/check

# Run tests
script/test
```

See [AGENTS.md](AGENTS.md) for full developer and AI-agent guidance.

---

[releases-shield]: https://img.shields.io/github/release/x-ian/ha-fronius-solarweb-forecast.svg?style=for-the-badge
[releases]: https://github.com/x-ian/ha-fronius-solarweb-forecast/releases
[hacs]: https://github.com/hacs/integration
[hacsbadge]: https://img.shields.io/badge/HACS-Custom-orange.svg?style=for-the-badge
[license-shield]: https://img.shields.io/github/license/x-ian/ha-fronius-solarweb-forecast.svg?style=for-the-badge
