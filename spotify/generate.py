#!/usr/bin/env python3
"""Generate an RSS 2.0 feed for a public Spotify playlist."""
import os
import time
import html
import requests
import xml.etree.ElementTree as ET
from email.utils import format_datetime
from datetime import datetime, timezone
from pathlib import Path

PLAYLIST_ID = "233SYcdWpA23ZLpqwkq20a"
PLAYLIST_URL = f"https://open.spotify.com/playlist/{PLAYLIST_ID}"
API_BASE = "https://api.spotify.com/v1"
TOKEN_URL = "https://accounts.spotify.com/api/token"
OUT = Path("spotify/playlist.xml")
HEADERS = {"User-Agent": "Spotify-Playlist-RSS/1.0"}

def get_token():
    client_id = os.environ["SPOTIFY_CLIENT_ID"].strip()
    refresh_token = os.environ["SPOTIFY_REFRESH_TOKEN"].strip()
    response = requests.post(
        TOKEN_URL,
        data={
            "grant_type": "refresh_token",
            "refresh_token": refresh_token,
            "client_id": client_id,
        },
        timeout=30,
    )
    response.raise_for_status()
    return response.json()["access_token"]

def api_get(url, token, params=None):
    for attempt in range(5):
        response = requests.get(
            url,
            headers={**HEADERS, "Authorization": f"Bearer {token}"},
            params=params,
            timeout=30,
        )
        if response.status_code == 429:
            time.sleep(int(response.headers.get("Retry-After", "5")))
            continue
        response.raise_for_status()
        return response.json()
    raise RuntimeError("Spotify API rate limit persisted after retries")

def fetch_playlist(token):
    playlist = api_get(f"{API_BASE}/playlists/{PLAYLIST_ID}", token,
                       {"market": "CO", "fields": "name,description,external_urls,images,owner,items.total"})
    tracks = []
    url = f"{API_BASE}/playlists/{PLAYLIST_ID}/items"
    params = {"limit": 100, "offset": 0, "market": "CO",
              "fields": "items(added_at,item(name,type,uri,external_urls,artists(name),album(name,images,release_date,external_urls))),next,total"}
    while url:
        page = api_get(url, token, params)
        params = None
        for entry in page.get("items", []):
            item = entry.get("item") or {}
            if item.get("type") != "track" or not item.get("uri"):
                continue
            item["_added_at"] = entry.get("added_at")
            tracks.append(item)
        url = page.get("next")
    return playlist, tracks

def parse_date(value):
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None

def build_feed(playlist, tracks):
    root = ET.Element("rss", {"version": "2.0",
        "xmlns:atom": "http://www.w3.org/2005/Atom",
        "xmlns:content": "http://purl.org/rss/1.0/modules/content/",
        "xmlns:media": "http://search.yahoo.com/mrss/"})
    channel = ET.SubElement(root, "channel")
    ET.SubElement(channel, "title").text = f"{playlist.get('name', 'Spotify playlist')} — Spotify"
    ET.SubElement(channel, "link").text = PLAYLIST_URL
    ET.SubElement(channel, "description").text = (
        f"Todas las canciones de la playlist de Spotify. "
        f"Contenido y portadas pertenecen a sus respectivos titulares. "
        f"Escucha la playlist en Spotify: {PLAYLIST_URL}"
    )
    ET.SubElement(channel, "language").text = "es-CO"
    ET.SubElement(channel, "lastBuildDate").text = format_datetime(datetime.now(timezone.utc))
    ET.SubElement(channel, "image").append(ET.Element("url"))
    channel.find("image/url").text = "https://www.spotify.com/favicon.ico"
    ET.SubElement(channel.find("image"), "title").text = "Spotify"
    ET.SubElement(channel.find("image"), "link").text = PLAYLIST_URL
    ET.SubElement(channel, "{http://www.w3.org/2005/Atom}link",
                  {"href": PLAYLIST_URL, "rel": "self", "type": "application/rss+xml"})

    for index, track in enumerate(tracks):
        artists = ", ".join(a.get("name", "") for a in track.get("artists", []))
        album = track.get("album") or {}
        album_name = album.get("name", "")
        track_url = (track.get("external_urls") or {}).get("spotify", "")
        album_url = (album.get("external_urls") or {}).get("spotify", track_url)
        images = album.get("images") or []
        image_url = images[0].get("url") if images else ""
        added = parse_date(track.get("_added_at"))
        title = track.get("name", "Canción sin título")
        item = ET.SubElement(channel, "item")
        ET.SubElement(item, "title").text = f"{title} — {artists}" if artists else title
        ET.SubElement(item, "link").text = track_url or PLAYLIST_URL
        ET.SubElement(item, "guid", {"isPermaLink": "false"}).text = track.get("uri", f"{PLAYLIST_ID}:{index}")
        if added:
            ET.SubElement(item, "pubDate").text = format_datetime(added)
        description = (
            f'<a href="{html.escape(track_url or PLAYLIST_URL, quote=True)}">'
            f'{html.escape(title)}</a>'
            + (f" — {html.escape(artists)}" if artists else "")
            + (f"<br/>Álbum: <a href=\"{html.escape(album_url, quote=True)}\">{html.escape(album_name)}</a>" if album_name else "")
            + (f'<br/><a href="{PLAYLIST_URL}">Abrir playlist en Spotify</a>' )
            + (f'<br/><img src="{html.escape(image_url, quote=True)}" alt="Portada del álbum"/>' if image_url else "")
            + '<br/>Música y portada: Spotify y sus respectivos titulares.'
        )
        ET.SubElement(item, "description").text = description
        ET.SubElement(item, "{http://purl.org/rss/1.0/modules/content/}encoded").text = description
        if image_url:
            ET.SubElement(item, "{http://search.yahoo.com/mrss/}content",
                          {"url": image_url, "medium": "image"})
            ET.SubElement(item, "enclosure",
                          {"url": image_url, "type": "image/jpeg", "length": "0"})

    return ET.ElementTree(root)

def main():
    token = get_token()
    playlist, tracks = fetch_playlist(token)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    tree = build_feed(playlist, tracks)
    ET.indent(tree, space="  ")
    tree.write(OUT, encoding="utf-8", xml_declaration=True)
    print(f"RSS generado: {OUT} — {len(tracks)} canciones")

if __name__ == "__main__":
    main()
