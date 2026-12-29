# Spotify Playlist RSS

RSS con todas las canciones de la playlist pública:

https://open.spotify.com/playlist/233SYcdWpA23ZLpqwkq20a

## Configuración inicial

1. Crea una aplicación en https://developer.spotify.com/dashboard.
2. Copia el **Client ID** y el **Client Secret** de la aplicación.
3. En el repositorio, abre **Settings → Secrets and variables → Actions**.
4. Crea estos dos secretos:
   - `SPOTIFY_CLIENT_ID`
   - `SPOTIFY_CLIENT_SECRET`
5. Abre **Actions → Update Spotify playlist RSS → Run workflow** para generar el primer feed.

Se utiliza el flujo OAuth **Client Credentials**, sin iniciar sesión con tu cuenta personal. La playlist debe ser pública y accesible mediante la Web API de Spotify.

## Feed

Una vez generado, el feed estará disponible en:

https://tvlosadaheredia-png.github.io/streaming-releases-rss/spotify/playlist.xml

El workflow se ejecuta diariamente a las 11:15 UTC (06:15 en Colombia) y también puede ejecutarse manualmente.

Cada canción incluye título, artista, álbum, portada, fecha de incorporación (cuando Spotify la proporciona) y enlace a Spotify. Los episodios de podcast y los elementos locales no se incluyen como canciones.

## Notas

- El feed contiene metadatos y enlaces; no descarga ni reproduce audio.
- Las portadas se muestran sin modificar y enlazan al contenido correspondiente de Spotify.
- Spotify puede cambiar los permisos, cuotas o condiciones de su API.
