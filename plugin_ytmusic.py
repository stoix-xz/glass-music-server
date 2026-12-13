"""YouTube Music metadata + lyrics through ytmusicapi (pip install ytmusicapi).
Base URL in the app: https://YOUR-SERVER/ytmusic

ytmusicapi gives songs, albums, artists and lyrics but NOT audio streams. Set the app's
Audio source to something else (for example "Match by name on Audius" or your own resolver).
Written from memory of the ytmusicapi docs: if a call fails on your version, check the traceback."""
from ytmusicapi import YTMusic

yt = YTMusic()  # no login needed for public search and lyrics


def search(q):
    out = []
    for r in yt.search(q, filter="songs", limit=25):
        vid = r.get("videoId")
        if not vid:
            continue
        thumbs = r.get("thumbnails") or [{}]
        out.append({
            "id": vid,
            "title": r.get("title"),
            "artist": ", ".join(a["name"] for a in r.get("artists", []) if a.get("name")),
            "album": (r.get("album") or {}).get("name") or r.get("title"),
            "duration": r.get("duration_seconds") or 0,
            "artwork": thumbs[-1].get("url", ""),
        })
    return out


def lyrics(artist, title, album, duration):
    hits = yt.search(artist + " " + title, filter="songs", limit=1)
    if not hits:
        return {}
    browse_id = yt.get_watch_playlist(hits[0]["videoId"]).get("lyrics")
    if not browse_id:
        return {}
    try:
        t = yt.get_lyrics(browse_id, timestamps=True)
        if t and t.get("hasTimestamps"):
            lrc = "\n".join("[%02d:%05.2f]%s" % (l.start_time // 60000, (l.start_time % 60000) / 1000, l.text) for l in t["lyrics"])
            return {"lrc": lrc}
    except Exception:
        pass
    plain = yt.get_lyrics(browse_id)
    return {"plain": plain["lyrics"]} if plain and plain.get("lyrics") else {}
