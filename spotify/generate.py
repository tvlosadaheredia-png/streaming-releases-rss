#!/usr/bin/env python3
"""Generate an RSS feed from Kworb's Spotify Colombia daily chart."""
import html
import re
import time
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import format_datetime
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin

import requests

CHART_URL = "https://kworb.net/spotify/country/co_daily.html"
OUT = Path("spotify/playlist.xml")
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; StreamingReleasesRSS/1.0)"}


class ChartParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.in_row = False
        self.in_cell = False
        self.cell_index = -1
        self.row = []
        self.cell_text = ""
        self.cell_links = []
        self.current_link = None
        self.rows = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "tr":
            self.in_row = True
            self.row = []
        elif self.in_row and tag in ("td", "th"):
            self.in_cell = True
            self.cell_index += 1
            self.cell_text = ""
            self.cell_links = []
        elif self.in_row and self.in_cell and tag == "a":
            self.current_link = {"href": attrs.get("href", ""), "text": ""}
            self.cell_links.append(self.current_link)

    def handle_data(self, data):
        if self.in_row and self.in_cell:
            self.cell_text += data
            if self.current_link is not None:
                self.current_link["text"] += data

    def handle_endtag(self, tag):
        if tag == "a":
            self.current_link = None
        elif tag in ("td", "th") and self.in_row and self.in_cell:
            self.row.append((self.cell_text.strip(), self.cell_links))
            self.in_cell = False
        elif tag == "tr" and self.in_row:
            if self.row:
                self.rows.append(self.row)
            self.in_row = False


def fetch_chart():
    response = requests.get(CHART_URL, headers=HEADERS, timeout=45)
    response.raise_for_status()
    parser = ChartParser()
    response.encoding = "utf-8"
    parser.feed(response.text)

    tracks = []
    for row in parser.rows:
        if len(row) < 3:
            continue
        position_text = row[0][0]
        if not position_text.isdigit():
            continue
        position = int(position_text)
        if position > 50:
            continue

        links = row[2][1]
        artist_links = [x for x in links if "/artist/" in x["href"]]
        track_link = next((x for x in links if "/track/" in x["href"]), None)
        if not track_link:
            continue

        track_id_match = re.search(r"/track/([A-Za-z0-9]+)", track_link["href"])
        if not track_id_match:
            continue
        track_id = track_id_match.group(1)
        artist = ", ".join(x["text"].strip() for x in artist_links if x["text"].strip())
        title = track_link["text"].strip()
        if not title:
            continue

        tracks.append({
            "position": position,
            "movement": row[1][0],
            "artist": artist,
            "title": title,
            "track_id": track_id,
            "url": f"https://open.spotify.com/track/{track_id}",
            "chart_url": urljoin(CHART_URL, track_link["href"]),
            "streams": row[6][0] if len(row) > 6 else "",
        })

    tracks.sort(key=lambda item: item["position"])
    if len(tracks) < 40:
        raise RuntimeError(f"Chart parsing returned only {len(tracks)} tracks; refusing to publish an incomplete feed.")
    return tracks[:50]


def get_cover(track_url):
    try:
        response = requests.get(
            "https://open.spotify.com/oembed",
            params={"url": track_url},
            headers=HEADERS,
            timeout=15,
        )
        if response.ok:
            return response.json().get("thumbnail_url", "")
    except (requests.RequestException, ValueError):
        pass
    return ""


def build_feed(tracks):
    root = ET.Element("rss", {
        "version": "2.0",
        "xmlns:atom": "http://www.w3.org/2005/Atom",
        "xmlns:content": "http://purl.org/rss/1.0/modules/content/",
        "xmlns:media": "http://search.yahoo.com/mrss/",
    })
    channel = ET.SubElement(root, "channel")
    title = "Spotify Colombia — Top 50 diario (Kworb)"
    ET.SubElement(channel, "title").text = title
    ET.SubElement(channel, "link").text = CHART_URL
    ET.SubElement(channel, "description").text = (
        "Las 50 canciones mejor clasificadas en el ranking diario de Spotify Colombia, "
        "según los datos publicados por Kworb. Abre cada canción en Spotify."
    )
    ET.SubElement(channel, "language").text = "es-CO"
    ET.SubElement(channel, "lastBuildDate").text = format_datetime(datetime.now(timezone.utc))
    ET.SubElement(channel, "{http://www.w3.org/2005/Atom}link", {
        "href": "https://tvlosadaheredia-png.github.io/streaming-releases-rss/spotify/playlist.xml",
        "rel": "self", "type": "application/rss+xml",
    })

    for track in tracks:
        item = ET.SubElement(channel, "item")
        item_title = f"{track['position']:02d}. {track['title']} — {track['artist']}"
        ET.SubElement(item, "title").text = item_title
        ET.SubElement(item, "link").text = track["url"]
        ET.SubElement(item, "guid", {"isPermaLink": "false"}).text = track["track_id"]
        description = (
            f"<b>Puesto:</b> {track['position']:02d}<br/>"
            f"<b>Artista:</b> {html.escape(track['artist'])}<br/>"
            f"<b>Movimiento:</b> {html.escape(track['movement'])}<br/>"
            f"<b>Reproducciones:</b> {html.escape(track['streams'])}<br/>"
            f'<a href="{track["chart_url"]}">Ver historial y datos en Kworb</a>'
        )
        ET.SubElement(item, "description").text = description
        ET.SubElement(item, "source", {"url": CHART_URL}).text = "Kworb — Spotify Daily Chart Colombia"
        cover = get_cover(track["url"])
        if cover:
            ET.SubElement(item, "{http://search.yahoo.com/mrss/}content", {
                "url": cover, "medium": "image",
            })
            ET.SubElement(item, "enclosure", {
                "url": cover, "type": "image/jpeg", "length": "0",
            })
        time.sleep(0.15)

    return ET.ElementTree(root)


def main():
    tracks = fetch_chart()
    tree = build_feed(tracks)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    ET.indent(tree, space="  ")
    tree.write(OUT, encoding="utf-8", xml_declaration=True)
    print(f"RSS generado: {OUT} — {len(tracks)} canciones del Top 50 diario de Colombia")


if __name__ == "__main__":
    main()
