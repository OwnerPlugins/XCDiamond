# -*- coding: utf-8 -*-
"""Stalker / Ministra (MAG) portal client - MAC authentication.

Clean-room implementation from the public Stalker portal protocol: handshake -> token ->
get_profile -> ordered lists -> create_link. It exposes the SAME interface as XtreamClient
(api.py), so browser, player, bouquets, downloads and EPG use it unchanged; core.client()
picks this class when the active account is a portal (username = MAC).

Phase 1: Live + VOD + account + short EPG + stream link, for the common MAG-250 portal.
Series/catchup are best-effort (Phase 2). A real get_profile (sn/device_id/signature derived
from the MAC) is sent, because many portals return the categories but no ordered lists until
a valid profile session exists.
"""

import hashlib
import json
import os
import re
import threading
import time

try:
    from urllib.parse import quote, urlparse
except ImportError:                       # Python 2
    from urllib import quote
    from urlparse import urlparse

from . import _
# net.urlencode: safe with accented text on Python 2
from .net import http_get, urlencode
from .store import TTLCache
from .api import (
    LIVE,
    VOD,
    SERIES,
    XtreamError,
    AuthError,
    throttled,
    _http_code,
    ITEMS_TTL,
    CACHE_ENTRIES)

MODELS = {
    "MAG250": "Mozilla/5.0 (QtEmbedded; U; Linux; C) AppleWebKit/533.3 (KHTML, like Gecko) "
              "MAG200 stbapp ver: 2 rev: 250 Safari/533.3",
    "MAG254": "Mozilla/5.0 (QtEmbedded; U; Linux; C) AppleWebKit/533.3 (KHTML, like Gecko) "
              "MAG254 stbapp ver: 2 rev: 250 Safari/533.3",
    "MAG256": "Mozilla/5.0 (QtEmbedded; U; Linux; C) AppleWebKit/533.3 (KHTML, like Gecko) "
              "MAG256 stbapp ver: 2 rev: 250 Safari/533.3",
    "MAG322": "Mozilla/5.0 (QtEmbedded; U; Linux; C) AppleWebKit/533.3 (KHTML, like Gecko) "
              "MAG322 stbapp ver: 2 rev: 250 Safari/533.3",
    "MAG420": "Mozilla/5.0 (QtEmbedded; U; Linux; C) AppleWebKit/533.3 (KHTML, like Gecko) "
              "MAG420 stbapp ver: 2 rev: 250 Safari/533.3",
}
DEFAULT_MODEL = "MAG250"

MAC_RE = re.compile(r"^([0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}$")


class _SessionExpired(XtreamError):
    """The portal refused the token: a new handshake is needed."""


def _auth_failed(reply):
    if not isinstance(reply, dict):
        return False
    text = (u"%s" % (reply.get("text") or reply.get("error") or u"")).lower()
    return "authorization failed" in text or "unauthorized" in text


PORTAL_HINTS = ("/c/", "/stalker_portal", "/portal.php", "/server/load.php")

# Diagnostics for real-portal tuning: raw requests/replies go to this file.
# Off in releases: the log contains the MAC and the session token.
# Switch on by creating the file /etc/enigma2/xc/stalker_debug (no restart of the box needed
# beyond reopening the plugin).
DEBUG = os.path.exists("/etc/enigma2/xc/stalker_debug")
LOG = "/tmp/xcd_stalker.log"
# the log lives in RAM (/tmp): start again beyond this size
LOG_MAX = 512 * 1024
# Phase 1 pulls whole categories at once (the browser is not paged yet). Stalker serves
# ~14 items per page, so cap how much we fetch to keep it responsive.
MAX_PAGES = 15
MAX_ITEMS = 500


def _log(msg):
    if not DEBUG:
        return
    try:
        mode = "a"
        if os.path.exists(LOG) and os.path.getsize(LOG) > LOG_MAX:
            mode = "w"
        with open(LOG, mode) as f:
            f.write("%s  %s\n" % (time.strftime("%H:%M:%S"), msg))
    except Exception:
        pass


def is_mac(text):
    return bool(MAC_RE.match((text or "").strip()))


def looks_like_portal(server, username):
    if is_mac(username):
        return True
    low = (server or "").lower()
    return any(h in low for h in PORTAL_HINTS)


def _s(v, default=u""):
    if v is None:
        return default
    try:
        return v if isinstance(v, type(u"")) else str(v)
    except Exception:
        return default


def _int(v, default=0):
    try:
        return int(v)
    except (TypeError, ValueError):
        return default


class StalkerClient(object):
    def __init__(self, server, mac, model=DEFAULT_MODEL, timeout=20):
        self.raw_server = server or u""
        self.mac = (mac or u"").strip().upper()
        # compatibility aliases (rest of the plugin reads these)
        self.username = self.mac
        self.password = u""
        self.model = model if model in MODELS else DEFAULT_MODEL
        self.timeout = timeout
        self._cache = TTLCache(CACHE_ENTRIES)
        # one handshake at a time (several threads ask)
        self._session_lock = threading.RLock()
        self.token = u""
        self.token_random = u""
        self.profile = {}
        self.epg_shift = 0
        self.server_delta = None
        self.max_connections = 0
        # MAG portals have no xmltv.php, only per-channel EPG
        self.has_xmltv = False
        self.active_connections = 0

        p = urlparse(server if "://" in (server or "")
                     else "http://" + (server or ""))
        self.scheme = p.scheme or "http"
        self.host = p.netloc
        self.server = "%s://%s" % (self.scheme, self.host)
        path = p.path or ""
        self.is_stalker_path = "stalker_portal" in path
        if self.is_stalker_path:
            self.endpoint = "%s/stalker_portal/server/load.php" % self.server
        else:
            self.endpoint = "%s/portal.php" % self.server
        self._endpoints = [self.endpoint,
                           "%s/portal.php" % self.server,
                           "%s/server/load.php" % self.server,
                           "%s/stalker_portal/server/load.php" % self.server]

        # identity derived from the MAC (standard MAG emulation)
        m = self.mac.encode("utf-8")
        self.sn = hashlib.md5(m).hexdigest().upper()[:13]
        self.device_id = hashlib.sha256(m).hexdigest().upper()
        self.signature = hashlib.sha256(
            (self.device_id + self.device_id).encode("utf-8")).hexdigest().upper()
        self.hw_version_2 = hashlib.sha1(m).hexdigest()
        self.prehash = hashlib.sha1(
            (self.sn + self.mac).encode("utf-8")).hexdigest()
        self.adid = hashlib.md5(
            (self.sn + self.mac).encode("utf-8")).hexdigest()

    # ---------------------------------------------------------------
    def _cookie(self):
        c = "mac=%s; stb_lang=en; timezone=Europe/London" % quote(
            self.mac, safe="")
        if self.is_stalker_path:
            c += "; adid=%s" % self.adid
        if self.token:
            c += "; token=%s" % self.token
        return c

    def _headers(self):
        h = {
            "User-Agent": MODELS[self.model],
            "X-User-Agent": "Model: %s; Link: WiFi" % self.model,
            "Referer": "%s/c/" % self.server,
            "Accept": "*/*",
            "Accept-Encoding": "identity",
            "Cookie": self._cookie(),
        }
        if self.token:
            h["Authorization"] = "Bearer %s" % self.token
        return h

    def _raw(self, endpoint, params):
        query = list(params) if isinstance(
            params, list) else list(
            params.items())
        query.append(("JsHttpRequest", "1-xml"))
        url = "%s?%s" % (endpoint, urlencode(query))

        def fetch():
            try:
                return http_get(url, self.timeout, headers=self._headers())
            except Exception as e:
                _log("ERR %s -> %s" % (url, e))
                if _http_code(e) in (401, 403):
                    raise _SessionExpired()
                raise
        data = throttled(self.server, fetch)
        if not data:
            _log("EMPTY %s" % url)
            return None
        if isinstance(data, bytes):
            data = data.decode("utf-8", "replace")
        _log("GET %s\n      -> %s" % (url, data[:500].replace("\n", " ")))
        try:
            return json.loads(data)
        except ValueError:
            _log("NOT-JSON (len %d)" % len(data))
            return None

    def _ensure_session(self):
        with self._session_lock:
            if not self.token:
                self._handshake()

    def _request(self, params):
        reply = self._raw(self.endpoint, params)
        if reply is None:
            for ep in self._endpoints:
                if ep == self.endpoint:
                    continue
                reply = self._raw(ep, params)
                if reply is not None:
                    self.endpoint = ep
                    break
        if _auth_failed(reply):
            raise _SessionExpired()
        return reply

    def _call(self, params, cache_secs=0):
        """A portal request; params is a list of (key, value). Returns the 'js' payload.
        An expired session (token refused) is renewed once, then the request is repeated."""
        if not self.host:
            raise XtreamError(_("Server not configured"))
        key = urlencode(params)
        if cache_secs:
            hit = self._cache.get(key, cache_secs)
            if hit is not None:
                return hit
        self._ensure_session()
        try:
            reply = self._request(params)
        except _SessionExpired:
            _log("session expired: new handshake")
            with self._session_lock:
                self.token = u""
                self._handshake()
            try:
                reply = self._request(params)
            except _SessionExpired:
                raise AuthError(
                    _("The portal refused the session (check URL and MAC)"), "auth")
        js = reply.get("js") if isinstance(reply, dict) else None
        if cache_secs and js is not None:
            self._cache.put(key, js)
        return js

    def _handshake(self):
        reply = self._raw(
            self.endpoint, [
                ("type", "stb"), ("action", "handshake"), ("token", ""), ("prehash", "0")])
        if reply is None:                              # try the other endpoint spellings
            for ep in self._endpoints:
                if ep == self.endpoint:
                    continue
                reply = self._raw(ep, [("type", "stb"), ("action", "handshake"),
                                       ("token", ""), ("prehash", "0")])
                if reply is not None:
                    self.endpoint = ep
                    break
        js = reply.get("js") if isinstance(reply, dict) else {}
        js = js if isinstance(js, dict) else {}
        token = _s(js.get("token"))
        if not token:
            raise AuthError(
                _("The portal refused the handshake (check URL and MAC)"),
                "error")
        self.token = token
        self.token_random = _s(js.get("random"))
        self._get_profile()

    def _get_profile(self):
        metrics = json.dumps({"mac": self.mac,
                              "sn": self.sn,
                              "model": self.model,
                              "type": "STB",
                              "uid": "",
                              "random": self.token_random},
                             separators=(",",
                                         ":"))
        params = [
            ("type", "stb"), ("action", "get_profile"),
            ("hd", "1"),
            ("ver", "ImageDescription: 0.2.18-r23-250; ImageDate: Thu Sep 13 2018; "
                    "PORTAL version: 5.3.0; API Version: JS API version: 343; "
                    "STB API version: 146; Player Engine version: 0x58c"),
            ("num_banks", "2"), ("sn", self.sn), ("stb_type", self.model),
            ("client_type", "STB"), ("image_version", "218"), ("video_out", "hdmi"),
            ("device_id", self.device_id), ("device_id2", self.device_id),
            ("signature", self.signature), ("auth_second_step", "1"),
            ("hw_version", "1.7-BD-00"), ("not_valid_token", "0"),
            ("metrics", quote(metrics)), ("hw_version_2", self.hw_version_2),
            ("timestamp", str(int(time.time()))), ("api_signature", "262"),
            ("prehash", self.prehash),
        ]
        try:
            self.profile = self._raw(self.endpoint, params) or {}
            self.profile = self.profile.get(
                "js", {}) if isinstance(
                self.profile, dict) else {}
            if not isinstance(self.profile, dict):
                self.profile = {}
            _log("profile id=%s status=%s" %
                 (self.profile.get("id"), self.profile.get("status")))
        except Exception as e:
            _log("profile error: %s" % e)
            self.profile = {}

    def clear_cache(self):
        self._cache.clear()
        with self._session_lock:
            self.token = u""
            self.profile = {}

    # ---------------------------------------------------------------
    def account(self, cache_secs=0):
        self._ensure_session()
        info = {}
        try:
            info = self._call([("type", "account_info"), ("action", "get_main_info")],
                              cache_secs=cache_secs) or {}
        except Exception:
            info = {}
        end = _s(info.get("end_date") or info.get("phone")
                 or (self.profile or {}).get("end_date"))
        state = "active"
        expires = end or _("Unlimited")
        for fmt in ("%B %d, %Y", "%Y-%m-%d", "%d.%m.%Y", "%d/%m/%Y"):
            try:
                t = time.mktime(time.strptime(end, fmt))
                expires = time.strftime("%d/%m/%Y", time.localtime(t))
                if t < time.time():
                    state = "expired"
                break
            except (ValueError, TypeError):
                continue
        return {
            "state": state,
            "status": _("Active") if state == "active" else _("Expired"),
            "expires": expires,
            "connections": u"? / ?",
            "message": _s((self.profile or {}).get("msg")),
            "trial": False,
            "timezone": _s((self.profile or {}).get("default_timezone")),
            "server_time": u"",
            "formats": ["ts"],
        }

    # ---------------------------------------------------------------
    def categories(self, kind):
        if kind == LIVE:
            js = self._call([("type", "itv"), ("action", "get_genres"),
                            ("sortby", "number")], cache_secs=600) or []
        elif kind == VOD:
            js = self._call([("type", "vod"), ("action", "get_categories"),
                            ("sortby", "number")], cache_secs=600) or []
        else:
            js = self._call([("type", "series"), ("action", "get_categories"),
                            ("sortby", "number")], cache_secs=600) or []
        out = []
        for c in js if isinstance(js, list) else []:
            cid = _s(c.get("id"))
            if cid in (
                "",
                "*",
                "0") and _s(
                c.get("title")).lower() in (
                "all",
                "tutti",
                    ""):
                continue
            out.append({"id": cid, "name": _s(c.get("title"), "?")})
        return out

    def _ordered(self, type_, base_params, cache_secs):
        rows = []
        page = 1
        while page <= MAX_PAGES:
            params = list(base_params) + [("p", str(page))]
            js = self._call(params, cache_secs=cache_secs)
            data = js.get("data") if isinstance(
                js, dict) else (
                js if isinstance(
                    js, list) else [])
            rows.extend(data or [])
            try:
                total = int(
                    js.get("total_items")) if isinstance(
                    js, dict) else len(rows)
                per = int(
                    js.get("max_page_items")) if isinstance(
                    js,
                    dict) else len(
                    data or [])
            except (TypeError, ValueError):
                total, per = len(rows), 0
            if page == 1:
                _log("ORDERED %s: page1=%d total=%s per=%s" %
                     (type_, len(data or []), total, per))
            if not data or per <= 0 or len(
                    rows) >= total or len(rows) >= MAX_ITEMS:
                break
            page += 1
        return rows

    def items(self, kind, category_id=None):
        key = ("items", kind, category_id or "")
        out = self._cache.get(key, ITEMS_TTL)
        if out is None:
            out = self._items(kind, category_id)
            self._cache.put(key, out)
        return out

    def _items(self, kind, category_id=None):
        cat = category_id or "*"
        _log("items kind=%s cat=%s" % (kind, cat))
        if kind == LIVE:
            rows = self._ordered("itv", [("type", "itv"), ("action", "get_ordered_list"),
                                         ("genre", cat), ("sortby", "number"),
                                         ("force_ch_link_check", "0"), ("fav", "0")], 0)
            out = []
            for it in rows:
                archive = _int(
                    it.get("tv_archive_duration")) or _int(
                    it.get("enable_tv_archive"))
                out.append({
                    "kind": LIVE, "id": _s(it.get("id")), "name": _s(it.get("name"), "?"),
                    "icon": self._logo(it), "rating": u"", "year": u"", "ext": "ts",
                    "tmdb": u"", "epg_id": _s(it.get("xmltv_id")), "added": u"",
                    "archive": bool(archive), "archive_days": _int(it.get("tv_archive_duration")),
                    "cat": _s(it.get("tv_genre_id")), "cmd": _s(it.get("cmd")),
                })
            return out
        if kind == VOD:
            rows = self._ordered("vod", [("type", "vod"), ("action", "get_ordered_list"),
                                         ("category", cat), ("sortby", "added")], 0)
            out = []
            for it in rows:
                out.append(
                    {
                        "kind": VOD, "id": _s(
                            it.get("id")), "name": _s(
                            it.get("name"), "?"), "icon": self._logo(it), "rating": _s(
                            it.get("rating_imdb") or it.get("rating")), "year": _s(
                            it.get("year")), "ext": "mp4", "tmdb": _s(
                            it.get("tmdb_id")), "epg_id": u"", "added": _s(
                                it.get("added")), "archive": False, "archive_days": 0, "cat": _s(
                                    it.get("category_id")), "cmd": _s(
                                        it.get("cmd")), "plot": _s(
                                            it.get("description")), })
            return out
        rows = self._ordered("series", [("type", "series"), ("action", "get_ordered_list"),
                                        ("category", cat), ("sortby", "added")], 0)
        out = []
        for it in rows:
            out.append(
                {
                    "kind": SERIES, "id": _s(
                        it.get("id")), "name": _s(
                        it.get("name"), "?"), "icon": self._logo(it), "rating": _s(
                        it.get("rating_imdb") or it.get("rating")), "year": _s(
                        it.get("year")), "tmdb": _s(
                            it.get("tmdb_id")), "plot": _s(
                                it.get("description")), "genre": _s(
                                    it.get("genre")), "added": _s(
                                        it.get("added")), "cat": _s(
                                            it.get("category_id")), "cmd": _s(
                                                it.get("cmd")), })
        return out

    def _logo(self, it):
        logo = _s(it.get("logo") or it.get("screenshot_uri")
                  or it.get("cover") or it.get("pic"))
        if logo and not logo.startswith("http"):
            logo = "%s/stalker_portal/misc/logos/320/%s" % (
                self.server, logo.lstrip("/"))
        return logo

    def has_catchup(self):
        """Cheap probe: look at the first page of live only (not the whole list).

        Sweeping every page here floods the portal and trips its rate limit,
        freezing the UI. One page is enough to know if archive exists.
        """
        try:
            params = [("type", "itv"), ("action", "get_ordered_list"),
                      ("genre", "*"), ("sortby", "number"),
                      ("force_ch_link_check", "0"), ("fav", "0"), ("p", "1")]
            js = self._call(params, cache_secs=300)
            rows = js.get("data") if isinstance(
                js, dict) else (
                js if isinstance(
                    js, list) else [])
            for it in rows or []:
                if _int(
                        it.get("tv_archive_duration")) or _int(
                        it.get("enable_tv_archive")):
                    return True
        except Exception as e:
            _log("has_catchup err %s" % e)
        return False

    # ---------------------------------------------------------------
    def short_epg(self, stream_id, limit=4):
        js = self._call([("type", "itv"), ("action", "get_short_epg"), ("ch_id", str(
            stream_id)), ("size", str(limit))], cache_secs=120) or []
        listings = js if isinstance(
            js, list) else (
            js.get("data") if isinstance(
                js, dict) else [])
        out = []
        for e in listings or []:
            try:
                start = int(e.get("start_timestamp") or 0) + self.epg_shift
                stop = int(e.get("stop_timestamp") or 0) + self.epg_shift
            except (TypeError, ValueError):
                start = stop = 0
            out.append({"title": _s(e.get("name")), "desc": _s(
                e.get("descr") or e.get("description")), "start": start, "stop": stop})
            if len(out) >= limit:
                break
        return out

    def catchup_table(self, stream_id):
        return []

    # create_link is a network request: callers resolve links in a thread
    # (player, downloads)
    remote_links = True

    def xmltv_url(self):
        return None

    def bouquet_url(self, item, live_ext="ts"):
        """Permanent address for an Enigma2 bouquet, without asking the portal.
        Only channels whose list cmd already holds a usable URL can go into a bouquet: links made
        by create_link carry a play_token that expires, so the bouquet would stop working."""
        if item.get("kind") != LIVE:
            return u""
        return self._direct_live(item.get("cmd") or u"")

    def catchup_url(self, stream_id, programme, ext="ts"):
        return u""

    # ---------------------------------------------------------------
    def vod_info(self, vod_id):
        js = self._call([("type", "vod"), ("action", "get_short_info"),
                        ("vod_id", str(vod_id))], cache_secs=3600)
        info = js if isinstance(js, dict) else {}
        info = info.get("info") if isinstance(info.get("info"), dict) else info
        return {
            "tmdb": _s(
                info.get("tmdb_id")),
            "name": _s(
                info.get("name")),
            "o_name": _s(
                info.get("o_name")),
            "plot": _s(
                info.get("description") or info.get("plot")),
            "cast": _s(
                info.get("actors")),
            "director": _s(
                info.get("director")),
            "genre": _s(
                info.get("genre") or info.get("genres_str")),
            "year": _s(
                info.get("year")),
            "duration": _s(
                info.get("time") or info.get("duration")),
            "rating": _s(
                info.get("rating_imdb") or info.get("rating")),
            "poster": self._logo(info),
            "backdrop": u"",
            "trailer": u"",
            "ext": "mp4",
        }

    def series_info(self, series_id):
        """Seasons/episodes of a series. Each portal row is a SEASON with a 'series' list of
        episode numbers and one base64 'cmd' for the whole season; the episode is chosen at
        create_link time with series=<episode number>."""
        js = self._call([("type", "series"), ("action", "get_ordered_list"),
                         ("movie_id", str(series_id)), ("category", "*"),
                         ("season_id", "0"), ("episode_id", "0"), ("sortby", "added")],
                        cache_secs=600)
        data = js.get("data") if isinstance(
            js, dict) else (
            js if isinstance(
                js, list) else [])
        _log("series_info id=%s rows=%d" % (series_id, len(data or [])))

        seasons = {}
        meta = {}
        for it in data or []:
            if not isinstance(it, dict):
                continue
            if not meta:
                meta = it                                   # first row carries the series metadata
            cmd = _s(it.get("cmd"))
            sid = _s(it.get("id"))
            snum = _int(sid.split(
                ":")[-1]) if ":" in sid else _int(it.get("season_number"))
            snum = snum or 1
            still = self._logo(it)
            dur = _s(it.get("time"))
            dur = u"" if dur.lower() in ("", "n/a") else dur
            eps = it.get("series")
            episodes = [_int(x) for x in eps] if isinstance(
                eps, list) and eps else [_int(it.get("episode_num"))]
            for e in episodes:
                seasons.setdefault(snum, []).append({
                    "kind": SERIES, "id": u"%s:e%d" % (sid, e), "season": snum, "episode": e,
                    "name": _("Episode %d") % e, "ext": "mp4", "plot": _s(it.get("description")),
                    "duration": dur, "image": still, "rating": u"",
                    "cmd": cmd, "series": e,
                })
        for lst in seasons.values():
            lst.sort(key=lambda x: x["episode"])

        y = _s(meta.get("year"))
        year = y[:4] if y[:4].isdigit() else u""
        rating = _s(meta.get("rating_imdb"))
        rating = u"" if rating.upper() in ("N/A", "") else rating
        return {
            "tmdb": _s(
                meta.get("tmdb_id") or meta.get("tmdb")),
            "name": _s(
                meta.get("name")),
            "plot": _s(
                meta.get("description")),
            "cast": _s(
                meta.get("actors")),
            "director": _s(
                meta.get("director")),
            "genre": _s(
                meta.get("genres_str") or meta.get("genre")),
            "rating": rating,
            "year": year,
            "poster": self._logo(meta),
            "backdrop": u"",
            "seasons": seasons,
        }

    # ---------------------------------------------------------------
    def _plain_url(self, cmd):
        """Strip the 'ffmpeg '/'ffrt ' prefix and expand %mac%, returning the URL only."""
        cmd = re.sub(r"%mac%", self.mac, cmd or u"", flags=re.IGNORECASE)
        parts = cmd.split(None, 1)
        if len(parts) == 2 and "://" in parts[1]:
            return parts[1].strip()
        return cmd.strip() if "://" in cmd else u""

    def _direct_live(self, cmd):
        """True-usable live URL already inside the channel's cmd, else ''.

        Many portals hand back a ready URL (stream + play_token filled) in the
        list. For those, create_link returns an EMPTY stream and kills playback,
        so the list cmd is both correct and one request cheaper. A localhost
        placeholder or an empty stream= means the portal must resolve it instead.
        """
        url = self._plain_url(cmd)
        if not url:
            return u""
        low = url.lower()
        if "localhost" in low or "127.0.0.1" in low:
            return u""
        if re.search(r"[?&]stream=(&|$)", url):   # stream= present but empty
            return u""
        return url

    def stream_url(self, item, live_ext="ts"):
        cmd = item.get("cmd") or u""
        if not cmd:
            return u""
        is_live = item.get("kind") == LIVE
        if is_live:
            direct = self._direct_live(cmd)
            if direct:
                return direct
        type_ = "itv" if is_live else "vod"
        # Series episode: the season shares one cmd; the episode is picked with
        # series=<number>.
        series = str(item.get("series") or item.get("episode") or "0")
        js = self._call([("type", type_), ("action", "create_link"), ("cmd", cmd),
                         ("series", series), ("forced_storage", "0"), ("disable_ad", "0"),
                         ("download", "0"), ("force_ch_link_check", "0")])
        link = u""
        if isinstance(js, dict):
            link = _s(js.get("cmd"))
        elif isinstance(js, list) and js:
            link = _s(js[0].get("cmd")) if isinstance(js[0], dict) else u""
        if link:
            link = self._plain_url(link) or re.sub(
                r"%mac%", self.mac, link, flags=re.IGNORECASE)
        # Live that resolved to an empty stream: fall back to the raw cmd URL.
        if is_live and (not link or re.search(r"[?&]stream=(&|$)", link)):
            return self._plain_url(cmd) or link or u""
        return link or u""
