"""Sensor platform for Fronius SolarWeb Forecast."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import UnitOfEnergy, UnitOfPower
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .api import ForecastPoint
from .const import CONF_PV_ID, DOMAIN
from .coordinator import SolarWebForecastCoordinator


@dataclass(frozen=True, kw_only=True)
class SolarWebForecastSensorDescription(SensorEntityDescription):
    """Sensor description with a value extractor."""

    value_fn: Callable[[SolarWebForecastCoordinator], float | None]
    attributes_fn: Callable[[SolarWebForecastCoordinator], dict[str, Any]] | None = None


def _value_field(field_name: str) -> Callable[[SolarWebForecastCoordinator], float | None]:
    def _get(coordinator: SolarWebForecastCoordinator) -> float | None:
        if coordinator.data is None:
            return None
        return getattr(coordinator.data, field_name)

    return _get


def _current_power_w(coordinator: SolarWebForecastCoordinator) -> float | None:
    point = coordinator.current_point()
    return round(point.power_w, 1) if point else None


def _current_energy_wh(coordinator: SolarWebForecastCoordinator) -> float | None:
    point = coordinator.current_point()
    return round(point.wh, 1) if point else None


def _forecast_attrs_power(coordinator: SolarWebForecastCoordinator) -> dict[str, Any]:
    return {"forecast": _build_forecast_list(coordinator.future_series(), unit="W")}


def _forecast_attrs_energy(coordinator: SolarWebForecastCoordinator) -> dict[str, Any]:
    return {"forecast": _build_forecast_list(coordinator.future_series(), unit="Wh")}


def _build_forecast_list(points: list[ForecastPoint], unit: str) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for p in points:
        if unit == "W":
            estimate = round(p.power_w, 1)
        else:
            estimate = round(p.wh, 3)
        out.append(
            {
                "period_start": p.start.isoformat(),
                "period_end": p.end.isoformat(),
                "pv_estimate": estimate,
            }
        )
    return out


SENSOR_DESCRIPTIONS: tuple[SolarWebForecastSensorDescription, ...] = (
    SolarWebForecastSensorDescription(
        key="today",
        translation_key="today",
        device_class=SensorDeviceClass.ENERGY,
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        icon="mdi:solar-power",
        value_fn=_value_field("today"),
    ),
    SolarWebForecastSensorDescription(
        key="today_remaining",
        translation_key="today_remaining",
        device_class=SensorDeviceClass.ENERGY,
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        icon="mdi:solar-power",
        value_fn=_value_field("today_remaining"),
    ),
    SolarWebForecastSensorDescription(
        key="tomorrow",
        translation_key="tomorrow",
        device_class=SensorDeviceClass.ENERGY,
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        icon="mdi:solar-power",
        value_fn=_value_field("tomorrow"),
    ),
    SolarWebForecastSensorDescription(
        key="in_2_days",
        translation_key="in_2_days",
        device_class=SensorDeviceClass.ENERGY,
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        icon="mdi:solar-power",
        value_fn=_value_field("in_2_days"),
    ),
    SolarWebForecastSensorDescription(
        key="power_forecast",
        translation_key="power_forecast",
        device_class=SensorDeviceClass.POWER,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfPower.WATT,
        icon="mdi:solar-power-variant",
        value_fn=_current_power_w,
        attributes_fn=_forecast_attrs_power,
    ),
    SolarWebForecastSensorDescription(
        key="energy_forecast",
        translation_key="energy_forecast",
        device_class=SensorDeviceClass.ENERGY,
        native_unit_of_measurement=UnitOfEnergy.WATT_HOUR,
        icon="mdi:solar-power-variant",
        value_fn=_current_energy_wh,
        attributes_fn=_forecast_attrs_energy,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the sensor platform."""
    coordinator: SolarWebForecastCoordinator = hass.data[DOMAIN][entry.entry_id]
    pv_id: str = entry.data[CONF_PV_ID]
    async_add_entities(
        SolarWebForecastSensor(coordinator, description, pv_id)
        for description in SENSOR_DESCRIPTIONS
    )


class SolarWebForecastSensor(
    CoordinatorEntity[SolarWebForecastCoordinator], SensorEntity
):
    """A forecast sensor sourced from the Fronius SolarWeb API."""

    entity_description: SolarWebForecastSensorDescription
    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: SolarWebForecastCoordinator,
        description: SolarWebForecastSensorDescription,
        pv_id: str,
    ) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator)
        self.entity_description = description
        self._attr_unique_id = f"{pv_id}_{description.key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, pv_id)},
            name="Fronius SolarWeb Forecast",
            manufacturer="Fronius",
            model="SolarWeb",
            configuration_url="https://www.solarweb.com",
        )

    @property
    def native_value(self) -> float | None:
        """Return the current value of the sensor."""
        return self.entity_description.value_fn(self.coordinator)

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        """Return the forecast attribute if the description provides one."""
        if self.entity_description.attributes_fn is None:
            return None
        return self.entity_description.attributes_fn(self.coordinator)
