"""Sensor platform for Asterisk Mailbox."""
from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import SensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST, CONF_PORT
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import slugify

from .const import CONF_NAME, DEFAULT_PORT, DOMAIN
from .coordinator import AsteriskCoordinator


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up sensors from config entry."""
    coordinator: AsteriskCoordinator = hass.data[DOMAIN][entry.entry_id]
    name = entry.options.get(CONF_NAME, entry.title or "Buzón Asterisk")
    host = entry.options.get(CONF_HOST, entry.data[CONF_HOST])
    port = entry.options.get(CONF_PORT, entry.data.get(CONF_PORT, DEFAULT_PORT))

    async_add_entities(
        [
            AsteriskMessageCountSensor(coordinator, entry, name, host, port),
            AsteriskLastCallerSensor(coordinator, entry, name, host, port),
        ]
    )


class AsteriskBaseSensor(CoordinatorEntity[AsteriskCoordinator], SensorEntity):
    """Base sensor with device info."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: AsteriskCoordinator,
        entry: ConfigEntry,
        name: str,
        host: str,
        port: int,
    ) -> None:
        super().__init__(coordinator)
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=name,
            manufacturer="Asterisk",
            model="Voicemail",
        )


class AsteriskMessageCountSensor(AsteriskBaseSensor):
    """Number of voicemail messages."""

    _attr_name = "Mensajes pendientes"
    _attr_icon = "mdi:voicemail"
    _attr_native_unit_of_measurement = "mensajes"

    def __init__(self, coordinator, entry, name, host, port):
        super().__init__(coordinator, entry, name, host, port)
        self._attr_unique_id = f"{entry.entry_id}_message_count"
        # Forzar entity_id predecible basado en el nombre del buzón
        self._attr_suggested_object_id = (
            f"{slugify(name)}_mensajes_pendientes"
        )

    @property
    def native_value(self) -> int:
        return len(self.coordinator.data or [])

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {"messages": self.coordinator.data or []}


class AsteriskLastCallerSensor(AsteriskBaseSensor):
    """Last caller ID."""

    _attr_name = "Último remitente"
    _attr_icon = "mdi:phone-incoming"

    def __init__(self, coordinator, entry, name, host, port):
        super().__init__(coordinator, entry, name, host, port)
        self._attr_unique_id = f"{entry.entry_id}_last_caller"
        self._attr_suggested_object_id = f"{slugify(name)}_ultimo_remitente"

    @property
    def native_value(self) -> str:
        messages = self.coordinator.data or []
        if not messages:
            return "Sin mensajes"
        info = messages[0].get("info", messages[0])
        return str(info.get("callerid", "Desconocido"))