import { LitElement, html, css } from "https://unpkg.com/lit@2.8.0/index.js?module";

// ---------------------------------------------------------------------------
// Tarjeta principal
// ---------------------------------------------------------------------------
class AsteriskMailboxCard extends LitElement {
  static get properties() {
    return {
      hass: { type: Object },
      config: { type: Object },
      _playingId: { type: String },
    };
  }

  static get styles() {
    return css`
      :host { display: block; }
      .card-content { padding: 16px; }
      .message-list { list-style: none; padding: 0; margin: 0; }
      .message-item {
        display: flex;
        justify-content: space-between;
        align-items: center;
        padding: 8px 0;
        border-bottom: 1px solid var(--divider-color);
      }
      .message-item:last-child { border-bottom: none; }
      .message-info { display: flex; flex-direction: column; }
      .caller { font-weight: bold; color: var(--primary-text-color); }
      .meta { font-size: 0.85em; color: var(--secondary-text-color); }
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
      .play-btn:hover { background: var(--secondary-background-color); }
      .play-btn svg { width: 24px; height: 24px; fill: currentColor; }
      .empty {
        text-align: center;
        color: var(--secondary-text-color);
        padding: 16px;
      }
      .error {
        color: var(--error-color);
        padding: 16px;
      }
      audio { display: none; }
    `;
  }

  setConfig(config) {
    if (!config.entity) {
      throw new Error("Debes definir una entidad (entity) en la configuración.");
    }
    this.config = config;
    this.targetMediaPlayer = config.media_player || null;
    this._playingId = null;
  }

  getCardSize() { return 3; }

  _playMessage(msgid) {
    if (!msgid) {
      console.warn("Asterisk Mailbox: mensaje sin msgid válido");
      return;
    }
    const mediaContentId = `media-source://asterisk_mbox/${msgid}`;

    // 1. Si hay un media_player configurado, enviar allí
    if (this.targetMediaPlayer) {
      this.hass.callService("media_player", "play_media", {
        entity_id: this.targetMediaPlayer,
        media_content_id: mediaContentId,
        media_content_type: "audio/mpeg",
      });
      return;
    }

    // 2. Si no, reproducir en el navegador con un <audio> oculto
    this._playingId = msgid;
    this.updateComplete.then(() => {
      const audio = this.shadowRoot.querySelector("audio");
      if (audio) {
        // Usamos la URL del media_source; HA la resuelve a un data URI o stream
        audio.src = mediaContentId;
        audio.play().catch((err) => {
          console.error("Error al reproducir en el navegador:", err);
          // Fallback: abrir la fuente de medios en el navegador de HA
          window.open(
            `/media-browser/${encodeURIComponent(mediaContentId)}`,
            "_blank"
          );
        });
      }
    });
  }

  _stopAudio() {
    const audio = this.shadowRoot.querySelector("audio");
    if (audio) {
      audio.pause();
      audio.currentTime = 0;
    }
    this._playingId = null;
  }

  render() {
    if (!this.hass || !this.config) return html``;

    const stateObj = this.hass.states[this.config.entity];
    if (!stateObj) {
      return html`<ha-card><div class="error">Entidad no encontrada: ${this.config.entity}</div></ha-card>`;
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
                    const isPlaying = this._playingId === msgid;
                    return html`
                      <li class="message-item">
                        <div class="message-info">
                          <span class="caller">${caller}</span>
                          <span class="meta">${date} • ${duration}s</span>
                        </div>
                        <button
                          class="play-btn"
                          @click=${() =>
                            isPlaying
                              ? this._stopAudio()
                              : this._playMessage(msgid)}
                          title=${isPlaying ? "Detener" : "Reproducir mensaje"}
                        >
                          ${isPlaying
                            ? html`<svg viewBox="0 0 24 24"><path d="M6,5H10V19H6V5M14,5H18V19H14V5Z" /></svg>`
                            : html`<svg viewBox="0 0 24 24"><path d="M8,5.14V19.14L19,12.14L8,5.14Z" /></svg>`}
                        </button>
                      </li>
                    `;
                  })}
                </ul>
              `}
          <audio
            @ended=${() => (this._playingId = null)}
            @error=${() => (this._playingId = null)}
          ></audio>
        </div>
      </ha-card>
    `;
  }
}

customElements.define("asterisk-mailbox-card", AsteriskMailboxCard);

// ---------------------------------------------------------------------------
// Editor visual de la tarjeta
// ---------------------------------------------------------------------------
class AsteriskMailboxCardEditor extends LitElement {
  static get properties() {
    return {
      hass: { type: Object },
      _config: { type: Object },
    };
  }

  setConfig(config) {
    this._config = config;
  }

  _valueChanged(ev) {
    if (!this._config || !this.hass) return;
    const target = ev.target;
    const newConfig = { ...this._config };

    if (target.configValue) {
      if (target.value === "") {
        delete newConfig[target.configValue];
      } else {
        newConfig[target.configValue] = target.value;
      }
    }

    this._config = newConfig;
    const event = new CustomEvent("config-changed", {
      detail: { config: newConfig },
      bubbles: true,
      composed: true,
    });
    this.dispatchEvent(event);
  }

  render() {
    if (!this.hass || !this._config) return html``;

    return html`
      <div class="card-config">
        <ha-textfield
          label="Título"
          .value=${this._config.title || ""}
          .configValue=${"title"}
          @input=${this._valueChanged}
        ></ha-textfield>

        <ha-entity-picker
          label="Sensor de mensajes pendientes"
          .hass=${this.hass}
          .value=${this._config.entity || ""}
          .configValue=${"entity"}
          .includeDomains=${["sensor"]}
          allow-custom-entity
          @value-changed=${this._valueChanged}
        ></ha-entity-picker>

        <ha-entity-picker
          label="Reproductor de medios (opcional)"
          .hass=${this.hass}
          .value=${this._config.media_player || ""}
          .configValue=${"media_player"}
          .includeDomains=${["media_player"]}
          allow-custom-entity
          @value-changed=${this._valueChanged}
        ></ha-entity-picker>
      </div>
    `;
  }

  static get styles() {
    return css`
      .card-config {
        display: flex;
        flex-direction: column;
        gap: 16px;
        padding: 16px;
      }
      ha-textfield, ha-entity-picker {
        width: 100%;
      }
    `;
  }
}

customElements.define("asterisk-mailbox-card-editor", AsteriskMailboxCardEditor);

// Registro de la tarjeta con editor visual
window.customCards = window.customCards || [];
window.customCards.push({
  type: "asterisk-mailbox-card",
  name: "Asterisk Mailbox",
  description: "Muestra los mensajes del buzón de Asterisk con botones de reproducción.",
  preview: true,
});

AsteriskMailboxCard.getConfigElement = () =>
  document.createElement("asterisk-mailbox-card-editor");
