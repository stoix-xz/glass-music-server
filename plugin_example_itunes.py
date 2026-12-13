"""Example plugin using only the standard library: iTunes search + LRCLIB lyrics.
Use it as a starting point. Base URL in the app: https://YOUR-SERVER/example_itunes"""
import json, urllib.parse, urllib.request


def _get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "GlassMusic-server/1.0"})
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.load(r)


def search(q):
    j = _get("https://itunes.apple.com/search?media=music&entity=song&limit=25&term=" + urllib.parse.quote(q))
    return [{"id": r["trackId"], "title": r["trackName"], "artist": r["artistName"],
             "album": r.get("collectionName"), "duration": r.get("trackTimeMillis", 30000) / 1000,
             "artwork": r.get("artworkUrl100", "").replace("100x100", "600x600"), "audio": r.get("previewUrl")}
            for r in j["results"]]


def lyrics(artist, title, album, duration):
    hits = _get("https://lrclib.net/api/search?q=" + urllib.parse.quote(artist + " " + title))
    for h in hits:
        if h.get("syncedLyrics"):
            return {"lrc": h["syncedLyrics"]}
    for h in hits:
        if h.get("plainLyrics"):
            return {"plain": h["plainLyrics"]}
    return {}
