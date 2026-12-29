# Streaming Releases RSS

Feeds RSS independientes de películas y series estrenadas recientemente y disponibles en Colombia.

## Servicios
- Netflix
- Prime Video
- HBO Max
- Disney+
- Apple TV+

## Configuración
Añade estos secretos en **Settings → Secrets and variables → Actions**:
- `TMDB_READ_ACCESS_TOKEN`: token de lectura de TMDB.
- `MOTN_API_KEY`: clave de Streaming Availability API (Movie of the Night).

La clave de Movie of the Night usada aquí es la de Developers Platform y se envía como `X-API-Key` a `https://api.movieofthenight.com/v4`.

## Feeds
Después de ejecutar correctamente el workflow y activar GitHub Pages desde la rama `main`, carpeta `/(root)`, estarán disponibles en:
- `feeds/netflix.xml`
- `feeds/prime.xml`
- `feeds/hbo.xml`
- `feeds/disney.xml`
- `feeds/apple.xml`

La URL pública será `https://tvlosadaheredia-png.github.io/streaming-releases-rss/feeds/netflix.xml` (cambia el nombre del archivo para cada servicio).

## Criterio de inclusión
Se consultan los cambios de tipo `new` de los últimos 31 días para Colombia. Después se consulta TMDB y solo se incluye un título cuando su fecha original de estreno (película: `release_date`; serie: `first_air_date`) también cae en esa ventana. Esto intenta separar estrenos originales de títulos antiguos recién incorporados al catálogo. La fecha de estreno depende de los datos disponibles en TMDB y puede variar por territorio.

## Ejecución
El workflow se ejecuta diariamente a las 11:00 UTC (06:00 Colombia) y también puede iniciarse manualmente desde Actions.


## Imágenes para Dream Launcher (16:9)
Los feeds priorizan imágenes horizontales para que las tarjetas se vean correctamente en Dream Launcher:

- **Series:** fondo horizontal (backdrop) de TMDB como primera opción; si no existe, fotograma (still) del episodio 1 de la temporada más reciente que ya haya comenzado a emitirse; después, fondo horizontal de Movie of the Night; por último, póster.
- **Películas:** fondo horizontal de TMDB; después, imagen horizontal de Movie of the Night; por último, póster.

Se utiliza la versión horizontal de mayor resolución disponible en las fuentes. Las imágenes se publican en `enclosure`, `media:content` y dentro de `content:encoded`.
