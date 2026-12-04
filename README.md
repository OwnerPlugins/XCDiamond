<h1 align="center">🎬 XC Diamond</h1>

<p align="center">
  <a href="https://github.com/OwnerPlugins/XCDiamond">
    <img src="https://img.shields.io/badge/Version-1.1-blue.svg" alt="Version">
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

**Advanced IPTV client for Enigma2 with Xtream Codes and Stalker/MAG portal support, powered by TMDB.**

XC Diamond lets you manage Xtream Codes and Stalker/MAG portal accounts side by side, with automatic protocol detection.

Enjoy Live TV, Movies and Series with rich TMDB details, posters, backdrops, cast, ratings, trailers, EPG and Catch-up support.

Successor of *XC Forever / XC Gold*.

> **XC Diamond does not include channels, playlists or accounts.** You must provide your own server or portal credentials and are responsible for the content you access and for complying with applicable laws and content owners' rights.

---

## 📺 Screenshots

<table align="center">
  <tr>
    <td align="center">
      <img src="https://raw.githubusercontent.com/OwnerPlugins/XCDiamond/main/screen/main.png" height="220">
    </td>
  </tr>
</table>

---

## Features

- **Xtream Codes & Stalker/MAG support:** manage both account types side by side with automatic protocol detection.
- **Live, Movies and Series:** browse content from Xtream and Stalker/MAG portals.
- **TMDB details:** posters, backdrops, title logos, ratings, age certification, genres, cast, director, plot and YouTube trailers.
- **Series management:** seasons and individual episodes, including portal series grouping and per-episode playback.
- **EPG guide:** full guide support with per-channel EPG for Stalker/MAG portals.
- **Catch-up:** detect portal Catch-up availability and access archived programmes when supported.
- **Search:** search across channels, movies and series.
- **Favorites and Continue Watching:** resume movies, episodes, Catch-up and downloads.
- **Category filtering:** select which categories to display using checkboxes, with Select All / None options. Particularly useful for portals with many countries and categories.
- **Optimized loading:** configurable network speed modes (Safe / Fast / Turbo) to control list loading performance.
- **Download panel:** manage movie and episode downloads, with scheduling and resume support.
- **Web interface:** manage accounts from a phone or computer on the same network, with account count and individual account status.
- **Web interface security:** access protected by a short 6-digit code or a long security token. The 6-digit code is displayed together with the complete address to enter in the browser.
- **Bouquets export:** one bouquet per account, category sub-bouquets and EPGImporter integration.
- **Server monitoring:** check account status, including Active, Banned, Disabled, Expired, Wrong Credentials and Unreachable.
- **Arabic and RTL support:** proper Arabic shaping and right-to-left text rendering.
- **Parental control:** protect content with a 4-digit PIN.
- **Help and Info screens:** built-in help and version/changelog information.
- **Multi-language:** English and Italian translations via gettext.
- **Multiple skins:** HD (1280), FHD (1920) and WQHD (2560).
- **Self-service licence management:** recover your box and unregister it directly from the licence screen.

### Performance and reliability

- Reduced portal traffic to help avoid server rate limits and temporary pauses.
- Cached responses and controlled network requests.
- Improved portal playback stability.
- Fixed black screens during portal Live TV and Series playback.
- Fixed portal EPG detection and XMLTV parsing issues.
- Fixed channel logo display and empty logo frames.
- Fixed background server-check errors when closing the Servers screen.

---

## Requirements

- Enigma2 receiver (OpenATV, OpenBlackHole, OpenPLi, etc.).
- Python 2 or Python 3, depending on receiver image compatibility.
- Xtream Codes account or Stalker/MAG portal credentials.
- Optional: `python3-yt-dlp` for trailers.
- Optional: EPGImporter for generated EPG guides.
- Optional: Arabic font for correct Arabic text rendering.

---

## Installation

Install the `.ipk` package or copy the plugin folder to:

```text
/usr/lib/enigma2/python/Plugins/Extensions/XCDiamond/
```

Then restart the Enigma2 GUI.

---

## First Run

1. Open **XC Diamond** from the Enigma2 plugin menu.
2. Go to **Servers > MENU > Add a server**.
3. Add your Xtream Codes account or Stalker/MAG portal.
4. Alternatively, configure accounts using the Web Interface.
5. XC Diamond automatically detects the connection protocol.
6. Select your account from the Servers screen and press **OK**.

Movie and series information is retrieved from TMDB. You can configure your own TMDB API key in Settings or in:

```text
/etc/enigma2/xc/tmdb.txt
```

Press **HELP** on any screen to display the available controls.

---

## Web Interface

The integrated Web Interface allows you to manage your accounts from another device on the same network.

Features include:

- Account overview and status monitoring.
- Add, edit and delete accounts.
- Activate accounts.
- Secure access using a 6-digit code or long token.
- Display of the complete browser address when using the short code.

---

## Files

```text
/etc/enigma2/xc/
    playlist.txt
    tmdb.txt
    webif.token
    favorites.json
    resume.json
    downloads.json
    searches.json
    protected.json
    server_cache.json

/etc/epgimport/xcd_*.xml
/etc/enigma2/userbouquet.xcd_*.tv
```

---

## Translations

Source strings are written in English. Translations are available in:

```text
locale/<lang>/LC_MESSAGES/
```

Use `update_translations.py` to extract and compile translations.

---

## Credits

- Movie and series information: **TMDB** (https://www.themoviedb.org).
- Trailers: **yt-dlp**.
- Fallback fonts: **DejaVu Sans**.

*This product uses the TMDB API but is not endorsed or certified by TMDB.*

---

## Author

**Lululla** (belfagor2005)

Support and discussion:

https://www.linuxsat-support.com

---

## License

GPL-v2.

---

## Support the Author

After many years and many plugins, a coffee is always welcome!

- PayPal: https://www.paypal.me/belfagor2005
- Ko-fi: https://ko-fi.com/lululla

