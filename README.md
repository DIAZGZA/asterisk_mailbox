# Asterisk Mailbox para Home Assistant

Integración personalizada para conectar el buzón de voz de un servidor **Asterisk** con **Home Assistant**.

---

## ¿Para qué sirve esta integración?

Esta integración permite monitorear y gestionar los mensajes de voz almacenados en tu centralita Asterisk directamente desde Home Assistant:

* **Estado del buzón:** Crea entidades que indican cuántos mensajes nuevos y guardados tienes pendientes.
* **Notificaciones y automatizaciones:** Permite lanzar avisos al móvil, altavoces inteligentes o luces cuando llega un nuevo mensaje de voz.
* **Reproducción y gestión:** Facilita consultar el remitente, la fecha del mensaje y escuchar las grabaciones desde tu panel de control (requiere tener configurado el servidor `asterisk_mbox_server` en tu máquina Asterisk).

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
3. Copia la carpeta `asterisk_mailbox` (situada dentro de `custom_components/`) en la ruta `/config/custom_components/` de tu instalación, de modo que quede así:
   ```text
   /config/custom_components/asterisk_mailbox/
   ```
4. **Reinicia Home Assistant** desde **Ajustes** > **Sistema** > **Reiniciar**.

---

## Configuración

Esta integración se configura mediante código YAML en tu archivo `configuration.yaml`.

### 1. Requisitos previos en Asterisk
Para que Home Assistant pueda comunicarse con Asterisk, debes tener instalado y ejecutándose el demonio **`asterisk_mbox_server`** en tu servidor Asterisk, apuntando al directorio de tu buzón de voz (por ejemplo, `/var/spool/asterisk/voicemail/default/100`).

### 2. Añadir configuración en `configuration.yaml`
Abre tu archivo `configuration.yaml` y añade las siguientes líneas adaptadas a tu servidor:

```yaml
asterisk_mbox:
  host: 192.168.1.100
  port: 12345
  password: TU_CONTRASEÑA_SEGURA
```


## Lovelace

  1. - Tarjeta Markdown lista para pegar en tu panel Buzón Asterisk (pulsando el icono del lápiz arriba a la derecha > Añadir tarjeta > Manual / Markdown)

    ---

## Tarjetas para Lovelace (Dashboard)

Al instalar la integración se crea automáticamente el panel lateral **Buzón Asterisk**. Puedes pulsar el icono del **lápiz** (arriba a la derecha) > **Añadir tarjeta** > **Manual** y pegar cualquiera de estos ejemplos:

### 1. Tarjeta detallada (contador + lista de mensajes)

Muestra el número total de mensajes pendientes junto con el remitente, la fecha y la duración de cada grabación:

```yaml
type: markdown
title: 📞 Buzón de Voz Asterisk
content: >
  {% set total = states('mailbox.asterisk_mbox') | int(0) %}
  {% set mensajes = state_attr('mailbox.asterisk_mbox', 'messages') or [] %}

  {% if total == 0 %}
    ✅ **No tienes mensajes nuevos** en el buzón de voz.
  {% else %}
    📩 Tienes **{{ total }} mensaje(s)** pendiente(s):
    ---
    {% for msg in mensajes %}
    {% set info = msg.info if msg.info is defined else msg %}
    * **De:** {{ info.callerid | default('Desconocido') }}
      * 📅 **Fecha:** {{ (info.origtime | int(0)) | timestamp_custom('%d/%m/%Y %H:%M') }}
      * ⏱️ **Duración:** {{ info.duration | default('0') }} seg.
    {% endfor %}
  {% endif %}
```

### 2. Tarjeta compacta (solo contador)

Si prefieres un indicador visual sencillo de tipo mosaico:

```yaml
type: tile
entity: mailbox.asterisk_mbox
name: Mensajes de Voz
icon: mdi:voicemail
color: amber
```

       
### Descripción de los parámetros

| Parámetro | Obligatorio | Descripción |
| :--- | :---: | :--- |
| **`host`** | Sí | Dirección IP o nombre de host del servidor donde corre `asterisk_mbox_server`. |
| **`port`** | Sí | Puerto TCP en el que escucha el servicio `asterisk_mbox_server` (por defecto suele ser `12345`). |
| **`password`** | Sí | Contraseña configurada en el servidor `asterisk_mbox_server` para autenticar la conexión. |

### 3. Aplicar cambios
1. Guarda el archivo `configuration.yaml`.
2. Ve a **Herramientas para desarrolladores** > **YAML** y pulsa en **Verificar configuración** para asegurarte de que no hay errores de sintaxis.
3. Reinicia Home Assistant para cargar la integración.
---

## 📌 Últimas Actualizaciones (v2.0.0 - [Fecha])

*   **Nuevas funcionalidades:**
    *   Se añadió la integración con la API de [Nombre del servicio].
    *   Nuevo panel de usuario para la gestión de perfiles.
*   **Mejoras y optimizaciones:**
    *   Reducción en un 30% del tiempo de carga en la base de datos.
    *   Refactorización del módulo de autenticación.
*   **Corrección de errores (Bugfixes):**
    *   Solucionado el error que impedía cerrar sesión en navegadores móviles.
    *   Corregido fallo de visualización en el botón de "Enviar".


## Reconocimientos

* Basado en el repositorio original de [@doucga](https://github.com/doucga/asterisk_mailbox) y en la integración heredada de Asterisk Voicemail para Home Assistant.
