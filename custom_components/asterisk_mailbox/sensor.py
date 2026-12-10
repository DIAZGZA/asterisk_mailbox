"""Sensor platform for Asterisk Voicemail."""

from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import SensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST, CONF_PORT
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import DOMAIN, SIGNAL_MESSAGE_UPDATE, AsteriskData


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Asterisk Voicemail sensors from a config entry."""
    data: AsteriskData = hass.data[DOMAIN]
    host: str = entry.options.get(CONF_HOST, entry.data[CONF_HOST])
    port: int = entry.options.get(CONF_PORT, entry.data[CONF_PORT])

    async_add_entities(
        [
            AsteriskUnreadMessagesSensor(data, entry, host, port),
            AsteriskLastCallerSensor(data, entry, host, port),
        ],
        update_before_add=True,
    )


class AsteriskBaseSensor(SensorEntity):
    """Base sensor for Asterisk Voicemail device."""

    _attr_has_entity_name = True

    def __init__(
        self,
        data: AsteriskData,
        entry: ConfigEntry,
        host: str,
        port: int,
    ) -> None:
        """Initialize the sensor."""
        self._data = data
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, f"{host}:{port}")},
            name=f"Asterisk Buzón ({host}:{port})",
            manufacturer="Asterisk / IssabelPBX",
            model="Asterisk Mailbox Server",
        )

    async def async_added_to_hass(self) -> None:
        """Register dispatcher callbacks when added to hass."""
        self.async_on_remove(
            async_dispatcher_connect(
                self.hass, SIGNAL_MESSAGE_UPDATE, self._handle_update
            )
        )

    @callback
    def _handle_update(self, messages: list[dict[str, Any]]) -> None:
        """Update sensor state when message list changes."""
        self.async_write_ha_state()


class AsteriskUnreadMessagesSensor(AsteriskBaseSensor):
    """Sensor showing the total number of voicemail messages."""

    _attr_name = "Mensajes pendientes"
    _attr_icon = "mdi:voicemail"
    _attr_native_unit_of_measurement = "mensajes"

    def __init__(
        self,
        data: AsteriskData,
        entry: ConfigEntry,
        host: str,
        port: int,
    ) -> None:
        """Initialize unread messages sensor."""
        super().__init__(data, entry, host, port)
        self._attr_unique_id = f"{entry.entry_id}_unread_messages"

    @property
    def native_value(self) -> int:
        """Return the number of messages."""
        if not isinstance(self._data.messages, list):
            return 0
        return len(self._data.messages)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return the list of messages as attribute for Lovelace cards."""
        if not isinstance(self._data.messages, list):
            return {"messages": []}
        return {"messages": self._data.messages}


class AsteriskLastCallerSensor(AsteriskBaseSensor):
    """Sensor showing the caller ID of the most recent voicemail."""

    _attr_name = "Último remitente"
    _attr_icon = "mdi:phone-incoming"

    def __init__(
        self,
        data: AsteriskData,
        entry: ConfigEntry,
        host: str,
        port: int,
    ) -> None:
        """Initialize last caller sensor."""
        super().__init__(data, entry, host, port)
        self._attr_unique_id = f"{entry.entry_id}_last_caller"

    @property
    def native_value(self) -> str:
        """Return the caller ID of the newest message."""
        if not isinstance(self._data.messages, list) or len(self._data.messages) == 0:
            return "Sin mensajes"
        newest = self._data.messages[0]
        info = newest.get("info", newest)
        return str(info.get("callerid", "Desconocido"))
