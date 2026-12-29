# Spotify Colombia — Top 50 diario RSS

Feed RSS con las primeras 50 canciones del **ranking diario de Spotify Colombia** publicado por Kworb.

- Fuente: https://kworb.net/spotify/country/co_daily.html
- Tipo de ranking: diario, por reproducciones en Colombia (no es la playlist editorial "Top 50 - Colombia").
- Feed: https://tvlosadahered ia-png.github.io/streaming-releases-rss/spotify/playlist.xml

## Actualización

GitHub Actions ejecuta el generador diariamente a las 11:15 UTC (06:15 en Colombia) y también permite ejecución manual.

El generador lee el ranking público de Kworb, toma las primeras 50 posiciones y crea un RSS con título, artista, puesto, movimiento, reproducciones, enlace de Spotify y portada cuando Spotify la facilita mediante oEmbed.

## Configuración

Ya no se necesitan los secretos `SPOTIFY_CLIENT_ID` ni `SPOTIFY_CLIENT_SECRET`. El feed se genera sin autenticación de Spotify.

## Notas

- Los datos del ranking proceden de Kworb; no es un feed oficial de Spotify.
- El feed incluye metadatos y enlaces, no audio.
- Si la página cambia su estructura o no ofrece suficientes canciones, el workflow falla de forma segura y no publica un feed incompleto.
