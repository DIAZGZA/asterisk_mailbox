"""Support for Asterisk Voicemail interface."""

from collections.abc import Callable
import logging
from typing import Any, cast

from asterisk_mbox import Client as asteriskClient
from asterisk_mbox.commands import (
    CMD_MESSAGE_CDR,
    CMD_MESSAGE_CDR_AVAILABLE,
    CMD_MESSAGE_LIST,
)
import voluptuous as vol

from homeassistant.components import frontend
from homeassistant.components.lovelace import DOMAIN as LOVELACE_DOMAIN
from homeassistant.components.lovelace.dashboard import LovelaceStorage
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST, CONF_PASSWORD, CONF_PORT
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import discovery
import homeassistant.helpers.config_validation as cv
from homeassistant.helpers.dispatcher import dispatcher_connect, dispatcher_send
from homeassistant.helpers.typing import ConfigType

_LOGGER = logging.getLogger(__name__)

DOMAIN = "asterisk_mbox"
PLATFORMS = ["sensor"]

SIGNAL_DISCOVER_PLATFORM = "asterisk_mbox.discover_platform"
SIGNAL_MESSAGE_REQUEST = "asterisk_mbox.message_request"
SIGNAL_MESSAGE_UPDATE = "asterisk_mbox.message_updated"
SIGNAL_CDR_UPDATE = "asterisk_mbox.cdr_updated"
SIGNAL_CDR_REQUEST = "asterisk_mbox.cdr_request"

CONFIG_SCHEMA = vol.Schema(
    {
        DOMAIN: vol.Schema(
            {
                vol.Required(CONF_HOST): cv.string,
                vol.Required(CONF_PASSWORD): cv.string,
                vol.Required(CONF_PORT, default=12345): cv.port,
            }
        )
    },
    extra=vol.ALLOW_EXTRA,
)


def setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Set up for the Asterisk Voicemail box via configuration.yaml."""
    if DOMAIN not in config:
        return True

    conf: dict[str, Any] = config[DOMAIN]
    hass.data[DOMAIN] = AsteriskData(
        hass, conf[CONF_HOST], conf[CONF_PORT], conf[CONF_PASSWORD], config
    )
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up Asterisk Voicemail from a config entry (UI)."""
    host: str = entry.options.get(CONF_HOST, entry.data[CONF_HOST])
    port: int = entry.options.get(CONF_PORT, entry.data[CONF_PORT])
    password: str = entry.options.get(CONF_PASSWORD, entry.data[CONF_PASSWORD])

    hass.data[DOMAIN] = await hass.async_add_executor_job(
        AsteriskData, hass, host, port, password, {}
    )

    url_path = "buzon-asterisk"
    dashboard_config = {
        "id": "buzon_asterisk",
        "url_path": url_path,
        "mode": "storage",
        "title": "Buzón Asterisk",
        "icon": "mdi:voicemail",
        "show_in_sidebar": True,
        "require_admin": False,
    }

    if (
        LOVELACE_DOMAIN in hass.data
        and url_path not in hass.data[LOVELACE_DOMAIN].dashboards
    ):
        hass.data[LOVELACE_DOMAIN].dashboards[url_path] = LovelaceStorage(
            hass, dashboard_config
        )

    if url_path not in hass.data.get("frontend_panels", {}):
        frontend.async_register_built_in_panel(
            hass,
            component_name="lovelace",
            sidebar_title="Buzón Asterisk",
            sidebar_icon="mdi:voicemail",
            frontend_url_path=url_path,
            config={"mode": "storage"},
            require_admin=False,
        )

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    entry.async_on_unload(entry.add_update_listener(async_reload_entry))
    return True


async def async_reload_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Reload config entry when options are updated."""
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a config entry cleanly without requiring a restart."""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)

    url_path = "buzon-asterisk"
    if url_path in hass.data.get("frontend_panels", {}):
        frontend.async_remove_panel(hass, url_path)
    if LOVELACE_DOMAIN in hass.data:
        hass.data[LOVELACE_DOMAIN].dashboards.pop(url_path, None)

    data: AsteriskData | None = hass.data.pop(DOMAIN, None)
    if data is not None:
        await hass.async_add_executor_job(data.close)

    return unload_ok


class AsteriskData:
    """Store Asterisk mailbox data."""

    def __init__(
        self,
        hass: HomeAssistant,
        host: str,
        port: int,
        password: str,
        config: dict[str, Any],
    ) -> None:
        """Init the Asterisk data object."""
        self.hass = hass
        self.config = config
        self.messages: list[dict[str, Any]] | None = None
        self.cdr: list[dict[str, Any]] | None = None
        self._unsub_dispatchers: list[Callable[[], None]] = []

        self._unsub_dispatchers.append(
            dispatcher_connect(
                self.hass, SIGNAL_MESSAGE_REQUEST, self._request_messages
            )
        )
        self._unsub_dispatchers.append(
            dispatcher_connect(self.hass, SIGNAL_CDR_REQUEST, self._request_cdr)
        )
        self._unsub_dispatchers.append(
            dispatcher_connect(
                self.hass, SIGNAL_DISCOVER_PLATFORM, self._discover_platform
            )
        )
        self.client = asteriskClient(host, port, password, self.handle_data)

    def close(self) -> None:
        """Disconnect signals and close socket connection."""
        for unsub in self._unsub_dispatchers:
            unsub()
        self._unsub_dispatchers.clear()

        if hasattr(self.client, "close"):
            try:
                self.client.close()
            except Exception as err:  # noqa: BLE001
                _LOGGER.debug("Error closing asterisk client: %s", err)

    @callback
    def _discover_platform(self, component: str) -> None:
        _LOGGER.debug("Adding mailbox %s", component)
        self.hass.async_create_task(
            discovery.async_load_platform(
                self.hass, "mailbox", component, {}, self.config
            )
        )

    @callback
    def handle_data(
        self, command: int, msg: list[dict[str, Any]] | dict[str, Any]
    ) -> None:
        """Handle changes to the mailbox."""
        if command == CMD_MESSAGE_LIST:
            msg = cast(list[dict[str, Any]], msg)
            _LOGGER.debug("AsteriskVM sent updated message list: Len %d", len(msg))
            old_messages = self.messages
            self.messages = sorted(
                msg, key=lambda item: item["info"]["origtime"], reverse=True
            )
            if not isinstance(old_messages, list):
                dispatcher_send(self.hass, SIGNAL_DISCOVER_PLATFORM, DOMAIN)
            dispatcher_send(self.hass, SIGNAL_MESSAGE_UPDATE, self.messages)
        elif command == CMD_MESSAGE_CDR:
            msg = cast(dict[str, Any], msg)
            _LOGGER.debug(
                "AsteriskVM sent updated CDR list: Len %d", len(msg.get("entries", []))
            )
            self.cdr = msg["entries"]
            dispatcher_send(self.hass, SIGNAL_CDR_UPDATE, self.cdr)
        elif command == CMD_MESSAGE_CDR_AVAILABLE:
            if not isinstance(self.cdr, list):
                _LOGGER.debug("AsteriskVM adding CDR platform")
                self.cdr = []
                dispatcher_send(self.hass, SIGNAL_DISCOVER_PLATFORM, "asterisk_cdr")
            dispatcher_send(self.hass, SIGNAL_CDR_REQUEST)
        else:
            _LOGGER.debug(
                "AsteriskVM sent unknown message '%d' len: %d", command, len(msg)
            )

    @callback
    def _request_messages(self) -> None:
        """Handle changes to the mailbox."""
        _LOGGER.debug("Requesting message list")
        self.client.messages()

    @callback
    def _request_cdr(self) -> None:
        """Handle changes to the CDR."""
        _LOGGER.debug("Requesting CDR list")
        self.client.get_cdr()
