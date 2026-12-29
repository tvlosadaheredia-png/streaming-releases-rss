# Spotify Top 50 - Colombia RSS

RSS con las canciones de la playlist oficial **Top 50 - Colombia** de Spotify:

https://open.spotify.com/playlist/37i9dQZEVXbOa2lmxNORXQ

## Configuración

En el repositorio, abre **Settings → Secrets and variables → Actions** y asegúrate de tener estos secretos:
- `SPOTIFY_CLIENT_ID`
- `SPOTIFY_CLIENT_SECRET`

No necesitas autorizar tu cuenta personal de Spotify. La generación utiliza OAuth Client Credentials.

## Feed

https://tvlosadaheredia-png.github.io/streaming-releases-rss/spotify/playlist.xml

El workflow se ejecuta diariamente a las 11:15 UTC (06:15 en Colombia) y también puede ejecutarse manualmente.

Cada canción incluye título, artista, álbum, portada, fecha de incorporación (cuando Spotify la proporciona) y enlace a Spotify. Los episodios de podcast y los elementos locales no se incluyen como canciones.

## Notas

- La playlist Top 50 - Colombia se actualiza diariamente en Spotify.
- El feed contiene metadatos y enlaces; no descarga ni reproduce audio.
- Las portadas se muestran sin modificar y enlazan al contenido correspondiente de Spotify.
- Spotify puede cambiar los permisos, cuotas o condiciones de su API.
