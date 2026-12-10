"""The Asterisk Mailbox integration."""
from __future__ import annotations

import json
import logging
from pathlib import Path

from homeassistant.components import frontend
from homeassistant.components.frontend import add_extra_js_url
from homeassistant.components.http import StaticPathConfig
from homeassistant.components.lovelace import DOMAIN as LOVELACE_DOMAIN
from homeassistant.components.lovelace.dashboard import LovelaceStorage
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST, CONF_PASSWORD, CONF_PORT, Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers.event import async_call_later
from homeassistant.util import slugify

from .const import CONF_NAME, DEFAULT_PORT, DOMAIN
from .coordinator import AsteriskCoordinator

_LOGGER = logging.getLogger(__name__)

PLATFORMS: list[Platform] = [Platform.SENSOR]

DASHBOARD_URL_PATH = "buzon-asterisk"
FRONTEND_URL_BASE = "/asterisk_mbox_static"
CARD_FILENAME = "asterisk-mailbox-card.js"
FRONTEND_REGISTERED_KEY = f"{DOMAIN}_frontend_registered"


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up Asterisk Mailbox from a config entry."""
    name = entry.options.get(CONF_NAME, entry.title or "Buzón Asterisk")
    host = entry.options.get(CONF_HOST, entry.data[CONF_HOST])
    port = entry.options.get(CONF_PORT, entry.data.get(CONF_PORT, DEFAULT_PORT))
    password = entry.options.get(CONF_PASSWORD, entry.data[CONF_PASSWORD])

    coordinator = AsteriskCoordinator(hass, host, port, password)
    await coordinator.async_config_entry_first_refresh()

    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = coordinator

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    _async_register_dashboard(hass)
    await _async_register_frontend(hass)

    async def _delayed_card(_now):
        await _async_ensure_dashboard_card(hass, entry, name, host, port)

    async_call_later(hass, 5, _delayed_card)

    entry.async_on_unload(entry.add_update_listener(_async_update_listener))
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a config entry."""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)

    if unload_ok:
        coordinator: AsteriskCoordinator = hass.data[DOMAIN].pop(entry.entry_id)
        await coordinator.async_close()

        await _async_remove_dashboard_card(hass, entry)

        if not hass.data.get(DOMAIN):
            _async_unregister_dashboard(hass)

    return unload_ok


async def _async_update_listener(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Reload when options change."""
    await hass.config_entries.async_reload(entry.entry_id)


# ---------------------------------------------------------------------------
# Registro del frontend (tarjeta JS)
# ---------------------------------------------------------------------------

async def _async_register_frontend(hass: HomeAssistant) -> None:
    """Registrar la ruta estática y el recurso de Lovelace (solo una vez)."""
    if hass.data.get(FRONTEND_REGISTERED_KEY):
        return

    local_path = Path(__file__).parent / "www"
    if not local_path.is_dir():
        _LOGGER.warning(
            "No se encontró el directorio www de Asterisk Mailbox, "
            "omitiremos el registro de la tarjeta personalizada"
        )
        return

    try:
        await hass.http.async_register_static_paths(
            [StaticPathConfig(FRONTEND_URL_BASE, str(local_path), False)]
        )
    except Exception as err:  # noqa: BLE001
        _LOGGER.warning("No se pudo registrar la ruta estática: %s", err)
        return

    # Leer versión del manifest para cache-busting
    manifest_path = Path(__file__).parent / "manifest.json"
    try:
        with open(manifest_path, encoding="utf-8") as f:
            version = json.load(f).get("version", "0")
    except Exception:  # noqa: BLE001
        version = "0"

    card_url = f"{FRONTEND_URL_BASE}/{CARD_FILENAME}?v={version}"

    lovelace = hass.data.get(LOVELACE_DOMAIN)
    resources = getattr(lovelace, "resources", None) if lovelace else None

    if resources is not None and hasattr(resources, "async_create_item"):
        if not getattr(resources, "loaded", True):
            async_call_later(
                hass,
                5,
                lambda _now: hass.async_create_task(
                    _async_register_frontend(hass)
                ),
            )
            return

        try:
            # Buscar por prefijo sin la query para detectar versiones antiguas
            existing = [
                item
                for item in resources.async_items()
                if item.get("url", "").startswith(FRONTEND_URL_BASE)
            ]
            if not existing:
                await resources.async_create_item(
                    {"url": card_url, "res_type": "module"}
                )
                _LOGGER.debug(
                    "Recurso de tarjeta Asterisk Mailbox registrado en Lovelace"
                )
            else:
                # Si ya existe pero con otra versión, actualizarla
                for item in existing:
                    if item.get("url") != card_url:
                        await resources.async_update_item(
                            item["id"],
                            {"url": card_url, "res_type": "module"},
                        )
                        _LOGGER.debug(
                            "Recurso de tarjeta actualizado a %s", card_url
                        )
            hass.data[FRONTEND_REGISTERED_KEY] = True
            return
        except Exception as err:  # noqa: BLE001
            _LOGGER.warning(
                "No se pudo registrar el recurso de Lovelace: %s", err
            )

    try:
        add_extra_js_url(hass, card_url)
        hass.data[FRONTEND_REGISTERED_KEY] = True
        _LOGGER.debug(
            "Tarjeta Asterisk Mailbox cargada vía add_extra_js_url"
        )
    except Exception as err:  # noqa: BLE001
        _LOGGER.warning(
            "No se pudo cargar la tarjeta vía add_extra_js_url: %s", err
        )


# ---------------------------------------------------------------------------
# Panel lateral
# ---------------------------------------------------------------------------

def _async_register_dashboard(hass: HomeAssistant) -> None:
    """Registrar el panel lateral 'Buzón Asterisk' (modo storage)."""
    if LOVELACE_DOMAIN not in hass.data:
        return

    if DASHBOARD_URL_PATH not in hass.data[LOVELACE_DOMAIN].dashboards:
        dashboard_config = {
            "id": "buzon_asterisk",
            "url_path": DASHBOARD_URL_PATH,
            "mode": "storage",
            "title": "Buzón Asterisk",
            "icon": "mdi:voicemail",
            "show_in_sidebar": True,
            "require_admin": False,
        }
        hass.data[LOVELACE_DOMAIN].dashboards[DASHBOARD_URL_PATH] = LovelaceStorage(
            hass, dashboard_config
        )

    if DASHBOARD_URL_PATH not in hass.data.get("frontend_panels", {}):
        frontend.async_register_built_in_panel(
            hass,
            component_name="lovelace",
            sidebar_title="Buzón Asterisk",
            sidebar_icon="mdi:voicemail",
            frontend_url_path=DASHBOARD_URL_PATH,
            config={"mode": "storage"},
            require_admin=False,
        )


def _async_unregister_dashboard(hass: HomeAssistant) -> None:
    """Eliminar el panel lateral cuando ya no quedan entradas."""
    if DASHBOARD_URL_PATH in hass.data.get("frontend_panels", {}):
        frontend.async_remove_panel(hass, DASHBOARD_URL_PATH)
    if LOVELACE_DOMAIN in hass.data:
        hass.data[LOVELACE_DOMAIN].dashboards.pop(DASHBOARD_URL_PATH, None)


# ---------------------------------------------------------------------------
# Tarjetas del dashboard
# ---------------------------------------------------------------------------

def _build_entity_id(name: str) -> str:
    """Construir el entity_id del sensor de mensajes pendientes a partir del nombre."""
    return f"sensor.{slugify(name)}_mensajes_pendientes"


async def _async_ensure_dashboard_card(
    hass: HomeAssistant, entry: ConfigEntry, name: str, host: str, port: int
) -> None:
    """Asegurar que este dispositivo tiene una tarjeta en el panel lateral."""
    lovelace = hass.data.get(LOVELACE_DOMAIN)
    if not lovelace or not hasattr(lovelace, "dashboards"):
        return

    dashboard = lovelace.dashboards.get(DASHBOARD_URL_PATH)
    if not dashboard or not hasattr(dashboard, "async_save"):
        return

    try:
        config = await dashboard.async_load(force=False)
    except Exception:  # noqa: BLE001
        config = {
            "views": [
                {"path": "default_view", "title": "Buzón Asterisk", "cards": []}
            ]
        }

    if not isinstance(config, dict):
        config = {"views": []}
    views = config.setdefault("views", [])
    if not views:
        views.append(
            {"path": "default_view", "title": "Buzón Asterisk", "cards": []}
        )
    view = views[0]
    cards = view.setdefault("cards", [])

    marker = f"asterisk_mbox:{entry.entry_id}"
    if any(isinstance(c, dict) and c.get("asterisk_marker") == marker for c in cards):
        return

    entity_id = _build_entity_id(name)

    # Tarjeta personalizada JS si el frontend está registrado, si no, fallback Markdown
    if hass.data.get(FRONTEND_REGISTERED_KEY):
        nueva_tarjeta = {
            "type": "custom:asterisk-mailbox-card",
            "entity": entity_id,
            "title": f"📞 {name} ({host}:{port})",
            "asterisk_marker": marker,
        }
    else:
        nueva_tarjeta = {
            "type": "markdown",
            "title": f"📞 {name} ({host}:{port})",
            "content": (
                f"{{% set total = states('{entity_id}') | int(0) %}}\n"
                f"{{% set mensajes = state_attr('{entity_id}', 'messages') or [] %}}\n"
                "{% if total == 0 %}✅ Sin mensajes nuevos.\n"
                "{% else %}📩 **{{ total }}** mensaje(s):\n"
                "{% for msg in mensajes %}"
                "{% set info = msg.info if msg.info is defined else msg %}"
                "{% set msgid = msg.id if msg.id is defined else (msg.msgid if msg.msgid is defined else info.get('msgid', '')) %}"
                "* **{{ info.callerid | default('Desconocido') }}** — "
                "{{ (info.origtime | int(0)) | timestamp_custom('%d/%m %H:%M') }} — "
                "{{ info.duration | default('0') }}s — "
                "[▶️ Reproducir](media-source://asterisk_mbox/{{ msgid }})\n"
                "{% endfor %}{% endif %}"
            ),
            "asterisk_marker": marker,
        }

    cards.append(nueva_tarjeta)

    try:
        await dashboard.async_save(config)
        _LOGGER.debug("Tarjeta añadida para %s (%s:%s)", name, host, port)
    except Exception as err:  # noqa: BLE001
        _LOGGER.warning("No se pudo guardar la tarjeta en el panel: %s", err)


async def _async_remove_dashboard_card(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Eliminar la tarjeta asociada a este entry cuando se desinstala."""
    lovelace = hass.data.get(LOVELACE_DOMAIN)
    if not lovelace or not hasattr(lovelace, "dashboards"):
        return
    dashboard = lovelace.dashboards.get(DASHBOARD_URL_PATH)
    if not dashboard or not hasattr(dashboard, "async_save"):
        return

    try:
        config = await dashboard.async_load(force=False)
    except Exception:  # noqa: BLE001
        return

    marker = f"asterisk_mbox:{entry.entry_id}"
    changed = False
    for view in config.get("views", []):
        cards = view.get("cards", [])
        new_cards = [
            c
            for c in cards
            if not (isinstance(c, dict) and c.get("asterisk_marker") == marker)
        ]
        if len(new_cards) != len(cards):
            view["cards"] = new_cards
            changed = True

    if changed:
        try:
            await dashboard.async_save(config)
        except Exception as err:  # noqa: BLE001
            _LOGGER.warning("No se pudo eliminar la tarjeta del panel: %s", err)
