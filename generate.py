import os
import html
import logging
import time
from datetime import datetime, timezone
from email.utils import format_datetime
from pathlib import Path

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")

MOTN_KEY = os.environ["MOTN_API_KEY"]
TMDB_TOKEN = os.environ["TMDB_READ_ACCESS_TOKEN"]
MOTN_BASE = "https://api.movieofthenight.com/v4"
TMDB_BASE = "https://api.themoviedb.org/3"
TMDB_IMAGE_BASE = "https://image.tmdb.org/t/p"
COUNTRY = "co"
LANGUAGE = "es"
SERVICES = {
    "netflix": "Netflix",
    "prime": "Prime Video",
    "hbo": "HBO Max",
    "disney": "Disney+",
    "apple": "Apple TV+",
}
# Include catalogue additions for titles and seasons. Individual episodes are
# intentionally excluded to keep the feeds useful in launcher recommendations.
ITEM_TYPES = ("show", "season")
MAX_ITEMS_PER_SERVICE = 30
MOTN_REQUEST_INTERVAL = 1.0
OUTPUT = Path("feeds")
def build_session(retries):
    retry = Retry(
        total=retries,
        connect=retries,
        read=retries,
        status=retries,
        backoff_factor=3,
        status_forcelist=(429, 500, 502, 503, 504),
        allowed_methods=frozenset(["GET"]),
        respect_retry_after_header=True,
        backoff_max=120,
    )
    session = requests.Session()
    session.mount("https://", HTTPAdapter(max_retries=retry, pool_connections=12, pool_maxsize=12))
    return session


SESSION = build_session(8)
SESSION.headers.update({"X-API-Key": MOTN_KEY})
TMDB_SESSION = build_session(3)
TMDB_HEADERS = {"Authorization": f"Bearer {TMDB_TOKEN}", "accept": "application/json"}


def get_json(url, *, params=None, headers=None):
    response = TMDB_SESSION.get(url, params=params, headers=headers, timeout=(10, 60))
    response.raise_for_status()
    return response.json()


def get_changes(service_id, item_type):
    params = {
        "country": COUNTRY,
        "catalogs": service_id,
        "change_type": "new",
        "item_type": item_type,
        "output_language": LANGUAGE,
        "order_direction": "desc",
    }
    changes, shows = [], {}
    cursor = None
    seen_cursors = set()

    # Follow the API cursor until it reports that no more pages are available.
    # MOTN limits the historical window for "new" changes to the last 31 days.
    while len(changes) < MAX_ITEMS_PER_SERVICE:
        page_params = dict(params)
        if cursor:
            if cursor in seen_cursors:
                logging.warning("Cursor repetido de MOTN para %s (%s); se detiene la paginación", service_id, item_type)
                break
            seen_cursors.add(cursor)
            page_params["cursor"] = cursor

        # Pace requests across providers and pages to reduce 429 responses.
        time.sleep(MOTN_REQUEST_INTERVAL)
        response = SESSION.get(f"{MOTN_BASE}/changes", params=page_params, timeout=(10, 90))
        if not response.ok:
            raise requests.HTTPError(
                f"Movie of the Night API {response.status_code}: {response.text}",
                response=response,
            )
        payload = response.json()
        changes.extend(payload.get("changes", []))
        shows.update(payload.get("shows", {}))

        # We only need a small recent sample for each change type.
        if len(changes) >= MAX_ITEMS_PER_SERVICE:
            break

        next_cursor = payload.get("nextCursor")
        if not payload.get("hasMore") or not next_cursor:
            break
        cursor = next_cursor

    return changes, shows


def motn_horizontal_image(show):
    image_set = show.get("imageSet") or {}
    for image_type in ("horizontalBackdrop", "horizontalPoster"):
        image = image_set.get(image_type) or {}
        url = image.get("w1080") or image.get("w720") or image.get("w1440")
        if url:
            return url
    return ""


def tmdb_details(show, season_number=None):
    tmdb_id = show.get("tmdbId")
    if not tmdb_id or "/" not in tmdb_id:
        return None
    media_type, numeric_id = tmdb_id.split("/", 1)
    if media_type not in ("movie", "tv"):
        return None

    show_data = get_json(
        f"{TMDB_BASE}/{media_type}/{numeric_id}",
        params={"language": "es-CO"},
        headers=TMDB_HEADERS,
    )

    if season_number is not None:
        if media_type != "tv":
            logging.warning("Se ignoró una temporada asociada a un elemento que no es serie: %s", tmdb_id)
            return None
        data = get_json(
            f"{TMDB_BASE}/tv/{numeric_id}/season/{season_number}",
            params={"language": "es-CO"},
            headers=TMDB_HEADERS,
        )
        series_title = show_data.get("name") or show.get("title") or "Serie sin título"
        season_label = "Especiales" if int(season_number) == 0 else f"Temporada {season_number}"
        title = f"{series_title} — {season_label}"
        overview = data.get("overview") or show_data.get("overview") or show.get("overview") or ""
        date_text = data.get("air_date") or ""
        url = f"https://www.themoviedb.org/tv/{numeric_id}/season/{season_number}"
        kind = "Nueva temporada"
    else:
        data = show_data
        title = data.get("title") or data.get("name") or show.get("title") or "Sin título"
        overview = data.get("overview") or show.get("overview") or ""
        date_text = data.get("release_date") if media_type == "movie" else data.get("first_air_date")
        url = f"https://www.themoviedb.org/{media_type}/{numeric_id}"
        kind = "Película" if media_type == "movie" else "Serie"

    backdrop_path = show_data.get("backdrop_path")
    backdrop = f"{TMDB_IMAGE_BASE}/w1280{backdrop_path}" if backdrop_path else ""
    motn_image = motn_horizontal_image(show)
    # Dream Launcher uses 16:9 cards: never fall back to a vertical poster.
    image = backdrop or motn_image

    return {
        "title": title,
        "date_text": date_text or "",
        "overview": overview,
        "image": image,
        "url": url,
        "kind": kind,
    }


def make_rss(service_id, service_name):
    all_changes = []
    shows = {}
    for item_type in ITEM_TYPES:
        changes, item_shows = get_changes(service_id, item_type)
        all_changes.extend(changes)
        shows.update(item_shows)

    # MOTN can report the catalogue addition of a series and its first
    # season as two separate changes. When a season change exists for a
    # series in this service's batch, keep the season entry and suppress the
    # generic series entry so feeds do not show both "Title" and
    # "Title — Temporada 1" for the same catalogue addition.
    shows_with_season_changes = set()
    shows_with_season_tmdb_ids = set()
    for change in all_changes:
        if (
            change.get("changeType") == "new"
            and change.get("itemType") == "season"
            and change.get("showId")
        ):
            show_id = str(change["showId"])
            shows_with_season_changes.add(show_id)
            related_show = shows.get(change["showId"]) or shows.get(show_id) or {}
            tmdb_id = related_show.get("tmdbId")
            if tmdb_id:
                # Match by TMDB identity as well as MOTN showId. This guards
                # against ID type/format differences between MOTN change records.
                shows_with_season_tmdb_ids.add(str(tmdb_id).strip().lower())

    # Process the newest changes first so the 30-item cap keeps the latest
    # catalogue additions, including new seasons.
    def change_time(change):
        try:
            return float(change.get("timestamp") or 0)
        except (TypeError, ValueError):
            return 0

    all_changes.sort(key=change_time, reverse=True)
    items, seen = [], set()
    for change in all_changes:
        if len(items) >= MAX_ITEMS_PER_SERVICE:
            break
        item_type = change.get("itemType")
        if item_type == "show":
            show_id_key = str(change.get("showId"))
            related_show = shows.get(change.get("showId")) or shows.get(show_id_key) or {}
            tmdb_id_key = str(related_show.get("tmdbId") or "").strip().lower()
            if (
                show_id_key in shows_with_season_changes
                or (tmdb_id_key and tmdb_id_key in shows_with_season_tmdb_ids)
            ):
                continue
        if change.get("changeType") != "new" or item_type not in ITEM_TYPES:
            continue
        if (change.get("service") or {}).get("id") not in (None, service_id):
            continue

        show_id = change.get("showId")
        show = shows.get(show_id)
        if not show or not show_id:
            continue

        season_number = change.get("season") if item_type == "season" else None
        if item_type == "season" and season_number is None:
            logging.warning("Cambio de temporada sin número para %s; se omite", show_id)
            continue

        unique_key = (service_id, item_type, str(show_id), str(season_number or ""))
        if unique_key in seen:
            continue
        seen.add(unique_key)

        try:
            details = tmdb_details(show, season_number=season_number)
        except requests.RequestException as exc:
            logging.warning("TMDB no respondió para %s: %s", show.get("title"), exc)
            continue
        if not details:
            logging.warning("No se pudieron obtener detalles TMDB para %s", show.get("title"))
            continue

        timestamp = change.get("timestamp")
        try:
            pub_date = datetime.fromtimestamp(float(timestamp), timezone.utc) if timestamp else datetime.now(timezone.utc)
        except (TypeError, ValueError, OverflowError):
            pub_date = datetime.now(timezone.utc)

        description = html.escape(details["overview"])
        image = details["image"]
        image_html = (
            f'<p><img src="{html.escape(image, quote=True)}" alt="{html.escape(details["title"], quote=True)}" /></p>'
            if image else ""
        )
        stream_url = change.get("link") or details["url"]
        date_info = (
            f'<p>Fecha de estreno original: {html.escape(details["date_text"])}</p>'
            if details["date_text"] else ""
        )
        content = (
            f'{image_html}<p>{description}</p>'
            f'<p><b>{details["kind"]}</b></p>{date_info}'
            f'<p><a href="{html.escape(stream_url, quote=True)}">Ver en {html.escape(service_name)}</a></p>'
        )
        enclosure = (
            f'<enclosure url="{html.escape(image, quote=True)}" type="image/jpeg" />'
            if image else ""
        )
        media_content = (
            f'<media:content url="{html.escape(image, quote=True)}" medium="image" />'
            if image else ""
        )
        guid_suffix = f"{item_type}:{show_id}:{season_number}" if season_number is not None else f"{item_type}:{show_id}"
        item = f"""<item>
<title>{html.escape(details['title'])}</title>
<link>{html.escape(stream_url)}</link>
<guid isPermaLink="false">{html.escape(service_id + ':' + guid_suffix)}</guid>
<pubDate>{format_datetime(pub_date)}</pubDate>
<description>{description}</description>
<content:encoded><![CDATA[{content}]]></content:encoded>
{enclosure}
{media_content}
</item>"""
        items.append((pub_date, item))

    items.sort(key=lambda entry: entry[0], reverse=True)
    OUTPUT.mkdir(exist_ok=True)
    channel_items = "\n".join(item for _, item in items)
    xml = f'''<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:content="http://purl.org/rss/1.0/modules/content/" xmlns:media="http://search.yahoo.com/mrss/">
<channel>
<title>{html.escape(service_name)} · Novedades del catálogo en Colombia</title>
<link>https://www.themoviedb.org/</link>
<description>Películas, series y nuevas temporadas incorporadas al catálogo de {html.escape(service_name)} Colombia.</description>
<language>es-co</language>
<lastBuildDate>{format_datetime(datetime.now(timezone.utc))}</lastBuildDate>
{channel_items}
</channel>
</rss>'''
    (OUTPUT / f"{service_id}.xml").write_text(xml, encoding="utf-8")
    logging.info("%s: %d novedades publicadas", service_name, len(items))


def main():
    for service_id, service_name in SERVICES.items():
        try:
            make_rss(service_id, service_name)
        except requests.RequestException as exc:
            # Keep the previously published feed intact if this provider is
            # temporarily rate-limited or unavailable.
            logging.error("Error consultando %s: %s. Se conserva el RSS anterior.", service_name, exc)
            continue


if __name__ == "__main__":
    main()
