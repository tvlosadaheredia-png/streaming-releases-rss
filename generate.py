import os
import html
import logging
from datetime import datetime, timedelta, timezone
from email.utils import format_datetime
from pathlib import Path
from urllib.parse import urljoin

import requests

logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")

MOTN_KEY = os.environ["MOTN_API_KEY"]
TMDB_TOKEN = os.environ["TMDB_READ_ACCESS_TOKEN"]
MOTN_BASE = "https://api.movieofthenight.com/v4"
TMDB_BASE = "https://api.themoviedb.org/3"
COUNTRY = "co"
LANGUAGE = "es"
WINDOW_DAYS = 31
SERVICES = {
    "netflix": "Netflix",
    "prime": "Prime Video",
    "hbo": "HBO Max",
    "disney": "Disney+",
    "apple": "Apple TV+",
}
OUTPUT = Path("feeds")
SESSION = requests.Session()
SESSION.headers.update({"X-API-Key": MOTN_KEY})
TMDB_HEADERS = {"Authorization": f"Bearer {TMDB_TOKEN}", "accept": "application/json"}


def get_json(url, *, params=None, headers=None):
    response = requests.get(url, params=params, headers=headers, timeout=30)
    response.raise_for_status()
    return response.json()


def get_changes(service_id, since):
    params = {
        "country": COUNTRY,
        "catalogs": service_id,
        "change_type": "new",
        "item_type": "show",
        "output_language": LANGUAGE,
        "order_direction": "desc",
    }
    changes, shows = [], {}
    cursor = None
    for _ in range(8):
        page_params = dict(params)
        if cursor:
            page_params["cursor"] = cursor
        response = SESSION.get(f"{MOTN_BASE}/changes", params=page_params, timeout=30)
        if not response.ok:
            raise requests.HTTPError(f"Movie of the Night API {response.status_code}: {response.text}", response=response)
        payload = response.json()
        changes.extend(payload.get("changes", []))
        shows.update(payload.get("shows", {}))
        if not payload.get("hasMore") or not payload.get("nextCursor"):
            break
        cursor = payload["nextCursor"]
    return changes, shows


def tmdb_details(show):
    tmdb_id = show.get("tmdbId")
    if not tmdb_id or "/" not in tmdb_id:
        return None
    media_type, numeric_id = tmdb_id.split("/", 1)
    if media_type not in ("movie", "tv"):
        return None
    data = get_json(
        f"{TMDB_BASE}/{media_type}/{numeric_id}",
        params={"language": "es-CO"},
        headers=TMDB_HEADERS,
    )
    date_text = data.get("release_date") if media_type == "movie" else data.get("first_air_date")
    if not date_text:
        return None
    try:
        release_date = datetime.strptime(date_text, "%Y-%m-%d").replace(tzinfo=timezone.utc)
    except ValueError:
        return None
    title = data.get("title") or data.get("name") or show.get("title") or "Sin título"
    overview = data.get("overview") or show.get("overview") or ""
    poster_path = data.get("poster_path")
    poster = f"https://image.tmdb.org/t/p/w500{poster_path}" if poster_path else ""
    return {
        "title": title,
        "date": release_date,
        "date_text": date_text,
        "overview": overview,
        "poster": poster,
        "url": f"https://www.themoviedb.org/{media_type}/{numeric_id}",
        "kind": "Película" if media_type == "movie" else "Serie",
    }


def make_rss(service_id, service_name, since, until):
    changes, shows = get_changes(service_id, since)
    items, seen = [], set()
    for change in changes:
        if change.get("changeType") != "new" or change.get("itemType") != "show":
            continue
        if (change.get("service") or {}).get("id") not in (None, service_id):
            continue
        show_id = change.get("showId")
        show = shows.get(show_id)
        if not show or show_id in seen:
            continue
        seen.add(show_id)
        try:
            details = tmdb_details(show)
        except requests.RequestException as exc:
            logging.warning("TMDB no respondió para %s: %s", show.get("title"), exc)
            continue
        if not details or not (since.date() <= details["date"].date() <= until.date()):
            continue
        timestamp = change.get("timestamp")
        pub_date = datetime.fromtimestamp(timestamp, timezone.utc) if timestamp else details["date"]
        description = html.escape(details["overview"])
        poster_html = f'<p><img src="{html.escape(details["poster"], quote=True)}" alt="{html.escape(details["title"], quote=True)}" /></p>' if details["poster"] else ""
        stream_url = change.get("link") or details["url"]
        content = f'{poster_html}<p>{description}</p><p><b>{details["kind"]}</b> · Estreno original: {details["date_text"]}</p><p><a href="{html.escape(stream_url, quote=True)}">Ver en {html.escape(service_name)}</a></p>'
        item = f"""<item>
<title>{html.escape(details['title'])}</title>
<link>{html.escape(stream_url)}</link>
<guid isPermaLink="false">{html.escape(service_id + ':' + str(show_id))}</guid>
<pubDate>{format_datetime(pub_date)}</pubDate>
<description>{description}</description>
<content:encoded><![CDATA[{content}]]></content:encoded>
{f'<enclosure url="{html.escape(details["poster"], quote=True)}" type="image/jpeg" />' if details["poster"] else ""}
<media:content url="{html.escape(details['poster'], quote=True)}" medium="image" />
</item>"""
        items.append((pub_date, item))
    items.sort(key=lambda entry: entry[0], reverse=True)
    OUTPUT.mkdir(exist_ok=True)
    channel_items = "\n".join(item for _, item in items)
    xml = f'''<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:content="http://purl.org/rss/1.0/modules/content/" xmlns:media="http://search.yahoo.com/mrss/">
<channel>
<title>{html.escape(service_name)} · Estrenos originales en Colombia</title>
<link>https://www.themoviedb.org/</link>
<description>Películas y series con estreno original reciente y disponibles en {html.escape(service_name)} Colombia.</description>
<language>es-co</language>
<lastBuildDate>{format_datetime(datetime.now(timezone.utc))}</lastBuildDate>
{channel_items}
</channel>
</rss>'''
    (OUTPUT / f"{service_id}.xml").write_text(xml, encoding="utf-8")
    logging.info("%s: %d títulos publicados", service_name, len(items))


def main():
    now = datetime.now(timezone.utc)
    since = now - timedelta(days=WINDOW_DAYS)
    for service_id, service_name in SERVICES.items():
        try:
            make_rss(service_id, service_name, since, now)
        except requests.RequestException as exc:
            logging.error("Error consultando %s: %s", service_name, exc)
            raise


if __name__ == "__main__":
    main()
