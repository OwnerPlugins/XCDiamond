<h1 align="center">🎬 XC Diamond</h1>

<p align="center">
  <a href="https://github.com/OwnerPlugins/XCDiamond">
    <img src="https://img.shields.io/badge/Version-1.0-blue.svg" alt="Version">
  </a>

  <a href="https://www.enigma2.net">
    <img src="https://img.shields.io/badge/Enigma2-Plugin-ff6600.svg" alt="Enigma2">
  </a>

  <a href="https://python.org">
    <img src="https://img.shields.io/badge/Python-2.7%2F3.x-yellow.svg" alt="Python">
  </a>

  <a href="https://www.gnu.org/licenses/gpl-2.0">
    <img src="https://img.shields.io/badge/License-GPLv2-blue.svg" alt="License">
  </a>

  <a href="https://github.com/OwnerPlugins/XCDiamond/actions/workflows/pylint.yml">
    <img src="https://github.com/OwnerPlugins/XCDiamond/actions/workflows/pylint.yml/badge.svg" alt="Pylint">
  </a>

</p>

<p align="center">
  <a href="https://github.com/OwnerPlugins">
    <img src="https://komarev.com/ghpvc/?username=Belfagor2005&label=Repository%20Views&color=blueviolet" alt="Visitors">
  </a>
</p>

<p align="center">
  <a href="https://ko-fi.com/lululla">
    <img src="https://img.shields.io/badge/_-Donate-red.svg?logo=githubsponsors&labelColor=555555&style=for-the-badge" alt="Ko-fi">
  </a>

  <a href="https://paypal.me/belfagor2005">
    <img src="https://img.shields.io/badge/_-Donate-green.svg?logo=githubsponsors&labelColor=555555&style=for-the-badge" alt="PayPal">
  </a>
</p>



**Xtream Codes client with TMDB details for Enigma2.**

XC Diamond connects to an Xtream Codes server that **you already own** and shows your
Live, Movies and Series with rich details from TMDB: posters, backdrops, cast, ratings,
age certification, trailers and a full EPG guide. It is the successor of *XC Forever / XC Gold*.

> **XC Diamond contains no channels, playlists or accounts.** You provide your own
> Xtream Codes server, username and password. You are solely responsible for the
> content you access and for complying with the laws of your country and the rights
> of the content owners.

---


## 📺 Screenshots

<table align="center">
  <tr>
    <td align="center">
      <img src="https://raw.githubusercontent.com/OwnerPlugins/XCDiamond/main/screen/main.png" height="220">
    </td>
  </tr>
</table>



## Features

- **Live, Movies, Series** from any Xtream Codes (`player_api.php`) server.
- **TMDB details** for movies and series: poster, backdrop, title logo, rating and
  vote count, age certification, genres, country, cast, director, tagline, plot and
  **YouTube trailer** (needs `yt-dlp`). Series also show seasons, episodes and status,
  with per-episode stills and plot.
- **Full EPG guide** shown in the channel list and in the player, with a manual
  time correction (keys 7/8/9) for servers that send the wrong timestamps.
- **Series hidden inside VOD** are detected and grouped by season (Italian and
  English numbering: `S01E02`, `2x05`, `Season 2 Episode 3`, `Stagione 3 Episodio 4`, ...).
- **Search** across channels, movies and series at once.
- **Favorites** and **Continue watching** (resume for movies, episodes, catchup and downloads).
- **Catchup** (archive) for the channels the server keeps, when available.
- **Download panel** like the old XC: add movies/episodes, then choose when to
  download them (now, scheduled, or never). One at a time, resumes if interrupted.
- **Web interface** to manage your accounts from a phone or computer on the same
  network: add, edit, delete and activate servers from the browser. The Servers
  screen shows the address, an 8-character code and a **QR**; the code is required,
  so nobody on the network can read or change anything without it, and passwords
  are never shown.
- **Bouquets export** with one bouquet **per account** (named after it, so several
  servers do not overwrite each other), sub-bouquets per category and an
  **EPGImporter** guide, with an optional scheduled update.
- **Server list** read from `/etc/enigma2/xc/playlist.txt` (and any other `.txt` of
  that folder, e.g. `xclink.txt` of the old XC), checked in the background:
  Active / Banned / Disabled / Expired / Wrong credentials / Unreachable.
- **Arabic and other right-to-left scripts** are shaped and reordered correctly
  (connected letters, right-to-left), not just "not shown as boxes", when an Arabic
  font is present (see Requirements). Latin text is untouched.
- **Parental control** with a 4-digit PIN.
- **Help screen** and an **Info** screen with the version and changelog.
- **Multi-language** (English, Italian) via gettext.
- **Skins** for HD (1280), FHD (1920) and WQHD (2560).
- Gentle with the server: one request at a time, cached answers, and a pause when
  the server asks to slow down — to help avoid bans.

---

## Requirements

- An Enigma2 receiver (OpenATV, OpenBlackHole, OpenPLi, ...), Python 2 or 3.
- An Xtream Codes server with your own account.
- Optional: `python3-yt-dlp` for trailers (`opkg install python3-yt-dlp`).
- Optional: **EPGImporter** to load the generated EPG guide.
- Optional, for Arabic: an Arabic font with the presentation forms in the plugin's
  `fonts/` folder, e.g. `Traditional_Arabic.ttf` or `NotoNaskhArabic-Regular.ttf`
  (`DejaVuSans.ttf` is bundled for symbols and Latin/Cyrillic/Greek gaps).

---

## Installation

Install the `.ipk`, or copy the plugin folder to:

```
/usr/lib/enigma2/python/Plugins/Extensions/XCDiamond/
```

then restart the GUI.

---

## First run

1. Open **XC Diamond** from the plugin menu.
2. **Servers > MENU > Add a server**, or write it in `/etc/enigma2/xc/playlist.txt`:
   ```
   http://server.com:8080/get.php?username=USER&password=PASS&type=m3u_plus
   http://server.com:8080 USER PASS
   Name | http://server.com:8080 USER PASS
   ```
   You can also add and edit servers from the **web interface**: on the Servers
   screen, scan the QR with your phone or type `IP:8765/?t=CODE` in a browser.
3. In **Servers** choose the server with **OK**.
4. Movie and series details work out of the box. You can set **your own free TMDB key**
   in Settings or in `/etc/enigma2/xc/tmdb.txt`.

Press **HELP** on any screen for the keys of that screen.

---

## Files

```
/etc/enigma2/xc/
    playlist.txt     your servers (and other .txt lists)
    tmdb.txt         your TMDB key (optional)
    webif.token      web interface code
    favorites.json   resume.json   downloads.json
    searches.json    protected.json   server_cache.json
/etc/epgimport/xcd_*.xml             EPGImporter guide (one per account)
/etc/enigma2/userbouquet.xcd_*.tv    exported bouquets (one per account)
```

---

## Translations

Source strings are English; translations live in `locale/<lang>/LC_MESSAGES/`.
`update_translations.py` extracts the strings, updates the `.pot`/`.po` and compiles
the `.mo`. Google auto-translation is **opt-in** (it rate-limits data-center IPs, so it
is skipped in CI): run it locally with

```
TRANSLATE_ONLINE=1 python3 update_translations.py
```

then commit the updated `.po` files and `translation_cache.json`.

---

## Credits

- Movie and series data: **TMDB** ([themoviedb.org](https://www.themoviedb.org)).
  *This product uses the TMDB API but is not endorsed or certified by TMDB.*
- Trailers: **yt-dlp**.
- Fallback font: **DejaVu Sans** (Bitstream Vera / DejaVu license). Arabic shaping uses
  an Arabic font you provide (e.g. Noto Naskh Arabic, OFL).

## Author

**Lululla** (belfagor2005) — support and discussion on
[linuxsat-support.com](https://www.linuxsat-support.com).

## License

GPL-v2.

## Support the author

After many years and many plugins, a coffee is always welcome:

- PayPal: https://www.paypal.me/belfagor2005
- Ko-fi: https://ko-fi.com/lululla
