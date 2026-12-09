import voluptuous as vol
from homeassistant import config_entries
from homeassistant.const import CONF_HOST, CONF_PASSWORD, CONF_PORT

DOMAIN = "asterisk_mbox"

DATA_SCHEMA = vol.Schema({
    vol.Required(CONF_HOST): str,
    vol.Required(CONF_PORT, default=12345): int,
    vol.Required(CONF_PASSWORD): str,
})

class AsteriskMboxConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Config flow para Asterisk Mailbox."""

    VERSION = 1

    async def async_step_user(self, user_input=None):
        """Maneja el paso inicial cuando el usuario añade la integración desde la UI."""
        if user_input is not None:
            # Evita duplicados para el mismo host y puerto
            await self.async_set_unique_id(f"{user_input[CONF_HOST]}:{user_input[CONF_PORT]}")
            self._abort_if_unique_id_configured()

            return self.async_create_entry(
                title=f"Asterisk ({user_input[CONF_HOST]})",
                data=user_input,
            )

        return self.async_show_form(
            step_id="user",
            data_schema=DATA_SCHEMA,
        )
