# -*- coding: utf-8 -*-
"""XC Diamond - Xtream Codes client with TMDB details for Enigma2.
No lists included: server, username and password are entered by the user."""

from Plugins.Plugin import PluginDescriptor

from . import _, core


def _open_home(session):
    from .home import HomeScreen
    session.open(HomeScreen)


def _license_required():
    """True when the box licence is switched on (license_settings.py), read without importing
    the licence screen: if that import fails, the plugin must not open anyway."""
    try:
        from .license_settings import SERVER_URL, DEMO
    except ImportError:
        # same as license_box: no settings file = DEMO screen
        return True
    return bool(DEMO) or (SERVER_URL or "").startswith("https://")


def main(session, **kwargs):
    try:
        from .fonts import ensure_fonts
        ensure_fonts()                       # fallback font for Arabic etc. (once)
    except Exception as e:
        print("[XCDiamond] font: %s" % e)
    if _license_required():
        try:
            from . import license_box
            license_box.request_license(
                session, on_success=lambda: _open_home(session))
        except Exception as e:
            # an error in the licence check must not open the plugin (fail
            # closed)
            print("[XCDiamond] license: %s" % e)
            from Screens.MessageBox import MessageBox
            session.open(
                MessageBox, _("The licence check failed: %s") %
                e, MessageBox.TYPE_ERROR)
        return
    _open_home(session)


def sessionstart(reason, session=None, **kwargs):
    """At Enigma2 start: timer for the automatic bouquet update and the daily version check."""
    if reason == 0:
        try:
            from .fonts import ensure_fonts
            ensure_fonts()                   # register the fallback font at boot too
        except Exception as e:
            print("[XCDiamond] font: %s" % e)
        try:
            from .net import run_async, prune_cache
            # /tmp is RAM: trim posters and TMDB answers
            run_async(prune_cache)
        except Exception as e:
            print("[XCDiamond] cache: %s" % e)
        try:
            core.start_auto_bouquet()
        except Exception as e:
            print("[XCDiamond] bouquet timer start: %s" % e)
        try:
            core.start_download_scheduler()
        except Exception as e:
            print("[XCDiamond] download timer start: %s" % e)
        try:
            from .about import start_auto_check
            start_auto_check(session)
        except Exception as e:
            print("[XCDiamond] update check: %s" % e)
        try:
            from . import webif
            # web interface to manage accounts (port 8765), if enabled
            webif.start()
        except Exception as e:
            print("[XCDiamond] webif: %s" % e)


def menu(menuid, **kwargs):
    if menuid == "mainmenu":
        return [(core.PLUGIN_NAME, main, "xcdiamond", 45)]
    return []


def Plugins(**kwargs):
    return [
        PluginDescriptor(
            name=core.PLUGIN_NAME,
            description=_("Xtream IPTV with TMDB details"),
            where=PluginDescriptor.WHERE_PLUGINMENU,
            icon="plugin.png",
            fnc=main),
        PluginDescriptor(
            name=core.PLUGIN_NAME,
            description=_("Xtream IPTV with TMDB details"),
            where=PluginDescriptor.WHERE_EXTENSIONSMENU,
            fnc=main),
        PluginDescriptor(
            name=core.PLUGIN_NAME,
            where=PluginDescriptor.WHERE_MENU,
            fnc=menu),
        PluginDescriptor(
            where=PluginDescriptor.WHERE_SESSIONSTART,
            fnc=sessionstart),
    ]
