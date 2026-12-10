# Asterisk Mailbox para Home Assistant

Integración personalizada para conectar el buzón de voz de un servidor **Asterisk** con **Home Assistant**.

> **Versión 2.0.2** — Migración a los estándares modernos de Home Assistant (2024.9+).
> Se elimina la dependencia de la plataforma `mailbox` (retirada del núcleo) y se reconstruye la integración sobre `DataUpdateCoordinator`, entidades `sensor` y `media_source`.

---

## ¿Para qué sirve esta integración?

Esta integración permite monitorear y gestionar los mensajes de voz almacenados en tu centralita Asterisk directamente desde Home Assistant:

* **Estado del buzón:** sensores que indican cuántos mensajes pendientes hay y quién es el último remitente.
* **Notificaciones y automatizaciones:** permite lanzar avisos al móvil, altavoces inteligentes o luces cuando llega un nuevo mensaje de voz.
* **Reproducción de grabaciones:** los mensajes aparecen en **Medios > Asterisk Voicemail** y también como enlaces directos en la tarjeta del panel.
* **Panel lateral automático:** al instalar la integración se crea el panel **Buzón Asterisk** en la barra lateral, con una tarjeta Markdown por cada buzón configurado.

---

## 🆕 Novedades de la versión 2.0.2

### Migración a los estándares actuales de Home Assistant

La plataforma `mailbox` fue **eliminada del núcleo de Home Assistant en la versión 2024.9.0**. La versión 1.x de esta integración dependía de ella, por lo que dejó de funcionar en versiones modernas de HA. La versión 2.0.2 reescribe la integración para no depender de esa plataforma:

| Antes (v1.x) | Ahora (v2.0.2) |
| :--- | :--- |
| Entidad `mailbox.asterisk_mbox` | Sensores `sensor.<nombre>_mensajes_pendientes` y `sensor.<nombre>_ultimo_remitente` |
| Dependencia de `homeassistant.components.mailbox` | `DataUpdateCoordinator` + entidades `sensor` + `media_source` |
| Reproducción solo desde el panel | Reproducción desde **Medios > Asterisk Voicemail** y enlaces `media-source://` en la tarjeta |
| Configuración solo por YAML | Configuración por UI (`config_flow`) + opciones editables en caliente |
| Panel lateral creado manualmente | Panel lateral y tarjetas generados automáticamente |

### Nombre del buzón configurable

Al añadir la integración desde la UI ahora se solicita un **nombre del buzón** (por ejemplo `Buzón Recepción` o `Buzón 100`). Ese nombre se usa para:

* El nombre del dispositivo en Home Assistant.
* El `entity_id` de los sensores, que pasa a ser predecible: `sensor.buzon_recepcion_mensajes_pendientes`.
* El título de la tarjeta generada automáticamente en el panel lateral.

Esto permite que, si se añaden varios dispositivos Asterisk, cada uno tenga su propia tarjeta con un `entity_id` claro y sin colisiones.

### Panel lateral y tarjetas automáticas

* Al instalar la integración se registra el panel **Buzón Asterisk** en la barra lateral (modo storage, editable como cualquier dashboard).
* Por cada buzón configurado se añade automáticamente una **tarjeta Markdown** con el contador de mensajes, el remitente, la fecha, la duración y un **enlace ▶️ Reproducir** que abre la grabación.
* Las tarjetas se identifican con un marcador interno (`asterisk_marker`) para evitar duplicados al recargar la integración.
* Al desinstalar una entrada de configuración, su tarjeta se elimina del panel; al eliminar la última, también se elimina el panel lateral.

### Reproducción de mensajes

Los mensajes de voz se exponen como fuente de medios **Asterisk Voicemail**. Desde **Medios** en la barra lateral se puede:

* Explorar la lista de mensajes.
* Reproducirlos directamente en el navegador.
* Enviarlos a un `media_player` (altavoz, TV, etc.) mediante el servicio `media_player.play_media` con `media_content_id: media-source://asterisk_mbox/<msgid>`.

Además, la tarjeta generada incluye un enlace **▶️ Reproducir** por cada mensaje que abre directamente la grabación.

---

## Instalación

### Opción 1: Instalación automática (vía HACS)

1. Abre **HACS** en tu interfaz de Home Assistant.
2. Haz clic en el menú de los tres puntos en la esquina superior derecha y selecciona **Repositorios personalizados**.
3. Introduce la URL del repositorio: `https://github.com/DIAZGZA/asterisk_mailbox`
4. En la categoría, selecciona **Integración** y pulsa **Añadir**.
5. Busca **Asterisk Voicemail** en HACS, entra en ella y pulsa **Descargar**.
6. **Reinicia Home Assistant** para aplicar los cambios.

### Opción 2: Instalación manual

1. Descarga este repositorio haciendo clic en **Code** > **Download ZIP** y descomprime el archivo.
2. Accede a la carpeta de configuración de tu Home Assistant (`/config` o `/homeassistant`) mediante Samba, SSH, File Editor o Studio Code Server.
3. Copia la carpeta `asterisk_mbox` (situada dentro de `custom_components/`) en la ruta `/config/custom_components/` de tu instalación, de modo que quede así:
   ```text
   /config/custom_components/asterisk_mbox/