"""DataUpdateCoordinator for Asterisk Mailbox."""
from __future__ import annotations

import logging
from datetime import timedelta
from typing import Any

from asterisk_mbox import Client as AsteriskClient
from asterisk_mbox.commands import CMD_MESSAGE_LIST
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)


class AsteriskCoordinator(DataUpdateCoordinator[list[dict[str, Any]]]):
    """Coordinator to manage Asterisk mailbox data."""

    def __init__(
        self,
        hass: HomeAssistant,
        host: str,
        port: int,
        password: str,
    ) -> None:
        """Initialize the coordinator."""
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=timedelta(seconds=30),
            always_update=False,
        )
        self.host = host
        self.port = port
        self.password = password
        self._client: AsteriskClient | None = None
        self._messages: list[dict[str, Any]] = []

    async def _async_setup(self) -> None:
        """Set up the client once."""
        await self.hass.async_add_executor_job(self._connect)

    def _connect(self) -> None:
        """Create and start the Asterisk client in executor."""
        self._client = AsteriskClient(
            self.host, self.port, self.password, self._handle_data
        )

    def _handle_data(self, command: int, msg: Any) -> None:
        """Handle push data from Asterisk server (runs in executor thread)."""
        if command == CMD_MESSAGE_LIST:
            self._messages = sorted(
                msg, key=lambda item: item["info"]["origtime"], reverse=True
            )
            # 从线程安全地触发 Coordinator 更新
            self.hass.loop.call_soon_threadsafe(
                self.async_set_updated_data, self._messages
            )

    async def _async_update_data(self) -> list[dict[str, Any]]:
        """Fetch latest messages by requesting from the client."""
        if self._client is None:
            raise UpdateFailed("Asterisk client not initialized")
        try:
            await self.hass.async_add_executor_job(self._client.messages)
        except Exception as err:
            raise UpdateFailed(f"Failed to request messages: {err}") from err
        return self._messages

    async def async_close(self) -> None:
        """Close the client connection."""
        if self._client is not None and hasattr(self._client, "close"):
            await self.hass.async_add_executor_job(self._client.close)
            self._client = None