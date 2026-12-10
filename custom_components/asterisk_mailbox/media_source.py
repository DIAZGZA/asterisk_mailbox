"""Media source for Asterisk Mailbox voicemail messages."""
from __future__ import annotations

import logging
from functools import partial
from typing import Any

from asterisk_mbox import ServerError
from homeassistant.components.media_player import BrowseError, MediaClass
from homeassistant.components.media_source import (
    BrowseMediaSource,
    MediaSource,
    MediaSourceItem,
    PlayMedia,
    Unresolvable,
)
from homeassistant.core import HomeAssistant

from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)


async def async_get_media_source(hass: HomeAssistant) -> AsteriskMediaSource:
    """Set up the media source."""
    return AsteriskMediaSource(hass)


class AsteriskMediaSource(MediaSource):
    """Provide voicemail audio as a media source."""

    name = "Asterisk Voicemail"

    def __init__(self, hass: HomeAssistant) -> None:
        super().__init__(DOMAIN)
        self.hass = hass

    async def async_resolve_media(self, item: MediaSourceItem) -> PlayMedia:
        """Resolve a message ID to a playable MP3."""
        coordinator = self._get_coordinator()
        if coordinator is None or coordinator._client is None:
            raise Unresolvable("Asterisk client not available")

        msgid = item.identifier
        try:
            data = await self.hass.async_add_executor_job(
                partial(coordinator._client.mp3, msgid, sync=True)
            )
        except ServerError as err:
            raise Unresolvable(f"Failed to fetch voicemail: {err}") from err

        # 将 mp3 bytes 临时保存为可访问文件，或直接返回 data URI
        # 这里使用 data URI，简单且无需额外 HTTP 路径
        import base64

        b64 = base64.b64encode(data).decode()
        return PlayMedia(
            url=f"data:audio/mpeg;base64,{b64}",
            mime_type="audio/mpeg",
        )

    async def async_browse_media(self, item: MediaSourceItem) -> BrowseMediaSource:
        """Browse voicemail messages."""
        coordinator = self._get_coordinator()
        if coordinator is None:
            raise BrowseError("Asterisk integration not loaded")

        messages = coordinator.data or []
        children = []
        for msg in messages:
            msgid = msg.get("id") or msg.get("msgid") or str(msg.get("info", {}).get("origtime", ""))
            info = msg.get("info", msg)
            caller = info.get("callerid", "Desconocido")
            duration = info.get("duration", 0)
            children.append(
                BrowseMediaSource(
                    domain=DOMAIN,
                    identifier=msgid,
                    media_class=MediaClass.MUSIC,
                    media_content_type="audio/mpeg",
                    title=f"{caller} ({duration}s)",
                    can_play=True,
                    can_browse=False,
                )
            )

        return BrowseMediaSource(
            domain=DOMAIN,
            identifier=None,
            media_class=MediaClass.DIRECTORY,
            media_content_type="",
            title="Buzón de voz",
            can_play=False,
            can_browse=True,
            children=children,
        )

    def _get_coordinator(self):
        """Get the first available coordinator."""
        domain_data = self.hass.data.get(DOMAIN, {})
        for coord in domain_data.values():
            return coord
        return None