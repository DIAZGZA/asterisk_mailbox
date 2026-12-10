import { LitElement, html, css } from "https://unpkg.com/lit@2.8.0/index.js?module";

class AsteriskMailboxCard extends LitElement {
  static get properties() {
    return {
      hass: { type: Object },
      config: { type: Object },
    };
  }

  static get styles() {
    return css`
      :host {
        display: block;
      }
      .card-content {
        padding: 16px;
      }
      .message-list {
        list-style: none;
        padding: 0;
        margin: 0;
      }
      .message-item {
        display: flex;
        justify-content: space-between;
        align-items: center;
        padding: 8px 0;
        border-bottom: 1px solid var(--divider-color);
      }
      .message-info {
        display: flex;
        flex-direction: column;
      }
      .caller {
        font-weight: bold;
        color: var(--primary-text-color);
      }
      .meta {
        font-size: 0.85em;
        color: var(--secondary-text-color);
      }
      .play-btn {
        background: none;
        border: none;
        cursor: pointer;
        color: var(--primary-color);
        padding: 8px;
        border-radius: 50%;
        display: flex;
        align-items: center;
        justify-content: center;
      }
      .play-btn:hover {
        background: var(--secondary-background-color);
      }
      .play-btn svg {
        width: 24px;
        height: 24px;
        fill: currentColor;
      }
      .empty {
        text-align: center;
        color: var(--secondary-text-color);
        padding: 16px;
      }
    `;
  }

  setConfig(config) {
    if (!config.entity) {
      throw new Error("Debes definir una entidad (entity) en la configuración.");
    }
    this.config = config;
    // Si el usuario define un media_player en la config, lo usamos.
    // Si no, abrimos el reproductor por defecto.
    this.targetMediaPlayer = config.media_player || null;
  }

  getCardSize() {
    return 3;
  }

  // --- Lógica de reproducción ---
  _playMessage(msgid) {
    if (!msgid) return;

    const mediaContentId = `media-source://asterisk_mbox/${msgid}`;
    
    if (this.targetMediaPlayer) {
      // Si hay un media_player configurado, enviamos el audio ahí
      this.hass.callService("media_player", "play_media", {
        entity_id: this.targetMediaPlayer,
        media_content_id: mediaContentId,
        media_content_type: "audio/mpeg",
      });
    } else {
      // Si no, abrimos el diálogo de reproducción de HA
      const event = new CustomEvent("hass-more-info", {
        detail: { entityId: this.config.entity },
        bubbles: true,
        composed: true,
      });
      this.dispatchEvent(event);
      // Nota: Para reproducir directamente en el navegador sin media_player,
      // el usuario tendría que ir a Medios > Asterisk Voicemail.
      // Un botón en la tarjeta no puede abrir el reproductor flotante de HA directamente
      // a menos que usemos el reproductor de medios integrado.
    }
  }

  render() {
    if (!this.hass || !this.config) {
      return html``;
    }

    const stateObj = this.hass.states[this.config.entity];
    if (!stateObj) {
      return html`<ha-card><div class="card-content">Entidad no encontrada: ${this.config.entity}</div></ha-card>`;
    }

    const total = parseInt(stateObj.state, 10) || 0;
    const messages = stateObj.attributes.messages || [];
    const title = this.config.title || "📞 Buzón de Voz Asterisk";

    return html`
      <ha-card .header=${title}>
        <div class="card-content">
          ${total === 0
            ? html`<div class="empty">✅ No tienes mensajes nuevos.</div>`
            : html`
                <ul class="message-list">
                  ${messages.map((msg) => {
                    const info = msg.info || msg;
                    const msgid = msg.id || msg.msgid || info.msgid || "";
                    const caller = info.callerid || "Desconocido";
                    const date = info.origtime
                      ? new Date(info.origtime * 1000).toLocaleString()
                      : "Fecha desconocida";
                    const duration = info.duration || "0";

                    return html`
                      <li class="message-item">
                        <div class="message-info">
                          <span class="caller">${caller}</span>
                          <span class="meta">${date} • ${duration}s</span>
                        </div>
                        <button
                          class="play-btn"
                          @click=${() => this._playMessage(msgid)}
                          title="Reproducir mensaje"
                        >
                          <svg viewBox="0 0 24 24">
                            <path d="M8,5.14V19.14L19,12.14L8,5.14Z" />
                          </svg>
                        </button>
                      </li>
                    `;
                  })}
                </ul>
              `}
        </div>
      </ha-card>
    `;
  }
}

// Registramos la tarjeta en el navegador
customElements.define("asterisk-mailbox-card", AsteriskMailboxCard);

// Añadimos la tarjeta al selector de tarjetas de HA
window.customCards = window.customCards || [];
window.customCards.push({
  type: "asterisk-mailbox-card",
  name: "Asterisk Mailbox",
  description: "Muestra los mensajes del buzón de Asterisk con botones de reproducción.",
  preview: true,
});