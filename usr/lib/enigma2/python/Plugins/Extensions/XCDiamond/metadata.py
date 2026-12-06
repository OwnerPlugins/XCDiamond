# -*- coding: utf-8 -*-
"""Movie and series details: IPTV server data + TMDB, merged into one dictionary.
Used by the browser side panel and by the detail screens (same lookup, written once).
No Enigma2 dependency: it can be tested on a PC."""

from . import _


def tmdb_lookup(tm, kind, name, year=None, tmdb_id=None):
    """TMDB data ({} when TMDB is off or does not answer)."""
    if tm is None or not tm.enabled:
        return {}
    try:
        return tm.lookup(kind, name, year, tmdb_id) or {}
    except Exception as e:
        print("[XCDiamond] tmdb %s: %s" % (name, e))
        return {}


def movie_info(client, tm, item):
    """Runs in a thread. Returns (server data, merged info) of a movie."""
    xt = {}
    try:
        xt = client.vod_info(item["id"]) or {}
    except Exception as e:
        print("[XCDiamond] vod_info %s: %s" % (item.get("id"), e))
    xt.setdefault("icon", item.get("icon"))
    tm_info = tmdb_lookup(tm, "movie", xt.get("name") or item["name"], xt.get(
        "year") or item.get("year"), xt.get("tmdb") or item.get("tmdb"))
    return xt, merge_info(xt, tm_info, item["name"])


def series_info(tm, item, xt=None):
    """Runs in a thread. Merged info of a series; xt: server data when already known."""
    if xt is None:
        xt = {
            "name": item["name"],
            "plot": item.get("plot"),
            "genre": item.get("genre"),
            "rating": item.get("rating"),
            "year": item.get("year"),
            "icon": item.get("icon")}
    xt.setdefault("icon", item.get("icon"))
    tm_info = tmdb_lookup(tm, "tv", xt.get("name") or item["name"], xt.get(
        "year") or item.get("year"), xt.get("tmdb") or item.get("tmdb"))
    return merge_info(xt, tm_info, item["name"])


def merge_info(xtream, tm, fallback_name=""):
    """Merge the IPTV server data with TMDB data (TMDB wins)."""
    xtream = xtream or {}
    tm = tm or {}

    def pick(*vals):
        for v in vals:
            if v:
                return v
        return ""
    return {
        "title": pick(tm.get("title"), xtream.get("name"), fallback_name),
        "original_title": tm.get("original_title", ""),
        "tagline": tm.get("tagline", ""),
        "year": pick(tm.get("year"), xtream.get("year")),
        "runtime": pick(tm.get("runtime"), _minutes(xtream.get("duration"))),
        "genres": pick(tm.get("genres"), xtream.get("genre")),
        # TMDB only (server ratings are unreliable)
        "rating": tm.get("rating", ""),
        "votes": tm.get("votes", 0),
        "director": pick(tm.get("director"), xtream.get("director")),
        "cast": pick(tm.get("cast"), xtream.get("cast")),
        "countries": tm.get("countries", ""),
        "overview": pick(tm.get("overview"), xtream.get("plot")),
        "poster": pick(tm.get("poster"), xtream.get("poster"), xtream.get("icon")),
        "backdrop": pick(tm.get("backdrop"), xtream.get("backdrop")),
        "tmdb": tm.get("tmdb", ""),
        "certification": tm.get("certification", ""),
        "logo": tm.get("logo", ""),
        "trailer": pick(tm.get("trailer"), xtream.get("trailer")),
        "source": "TMDB" if tm else _("IPTV server"),
        "seasons_count": tm.get("seasons_count", 0),
        "episodes_count": tm.get("episodes_count", 0),
        "status": tm.get("status", ""),
    }


def _minutes(text):
    """'01:47:30' or '107' -> '107 min' (server durations come in many formats)."""
    text = (text or u"").strip()
    parts = text.split(":")
    try:
        if len(parts) == 3:
            mins = int(parts[0]) * 60 + int(parts[1])
        elif len(parts) == 2:
            mins = int(parts[0])
        else:
            mins = int(float(text))
    except ValueError:
        return text
    return (u"%d min" % mins) if mins > 0 else u""


def _votes(n):
    """Compact vote count: 1234 -> '1.2k', 23000 -> '23k'."""
    try:
        n = int(n)
    except (TypeError, ValueError):
        return ""
    if n < 1000:
        return str(n)
    if n < 10000:
        return (u"%.1fk" % (n / 1000.0)).replace(u".0k", u"k")
    return u"%dk" % (n // 1000)


def meta_line(info, max_genres=0, genres=True):
    parts = []
    if info.get("year"):
        parts.append(info["year"])
    if info.get("certification"):
        parts.append(info["certification"])
    if info.get("runtime"):
        parts.append(info["runtime"])
    if info.get("rating"):
        rating = u"\u2605 %s" % info["rating"]
        vc = _votes(info.get("votes"))
        if vc:
            rating += u" (%s)" % vc
        parts.append(rating)
    if genres and info.get("genres"):
        g = info["genres"]
        if max_genres:
            g = u", ".join(g.split(", ")[:max_genres])
        parts.append(g)
    return u"   \u2022   ".join(parts)
