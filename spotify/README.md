# Spotify Playlist RSS

RSS con todas las canciones de la playlist pública:

https://open.spotify.com/playlist/233SYcdWpA23ZLpqwkq20a

## Autorización inicial

1. En Spotify for Developers, registra esta Redirect URI en tu aplicación: `http://127.0.0.1:5173`
2. Instala Python 3 y la dependencia: `pip install requests`
3. Descarga o clona este repositorio en tu computador.
4. Ejecuta desde la carpeta del repositorio: `python spotify/authorize.py`
5. Introduce tu Spotify Client ID. Se abrirá Spotify en el navegador para que autorices la aplicación.
6. Copia el refresh token que aparecerá en la terminal.
7. En GitHub, abre **Settings → Secrets and variables → Actions** y crea:
   - `SPOTIFY_CLIENT_ID`: el Client ID de tu aplicación.
   - `SPOTIFY_REFRESH_TOKEN`: el refresh token generado.
8. Ejecuta **Actions → Update Spotify playlist RSS → Run workflow**.

La autorización usa OAuth Authorization Code with PKCE. No requiere introducir ni guardar el Client Secret. El script se ejecuta localmente y muestra el refresh token solo en tu terminal. Trátalo como una contraseña: no lo compartas ni lo publiques.

El workflow renueva automáticamente el access token cuando genera el RSS. Los refresh tokens pueden caducar o revocarse; en ese caso será necesario autorizar de nuevo.

## Feed

https://tvlosadaheredia-png.github.io/streaming-releases-rss/spotify/playlist.xml

El workflow se ejecuta diariamente a las 11:15 UTC (06:15 en Colombia) y también puede ejecutarse manualmente.

Cada canción incluye título, artista, álbum, portada, fecha de incorporación (cuando Spotify la proporciona) y enlace a Spotify. Los episodios de podcast y los elementos locales no se incluyen como canciones.

## Notas

- El feed contiene metadatos y enlaces; no descarga ni reproduce audio.
- Las portadas se muestran sin modificar y enlazan al contenido correspondiente de Spotify.
- Spotify puede cambiar los permisos, cuotas o condiciones de su API.
