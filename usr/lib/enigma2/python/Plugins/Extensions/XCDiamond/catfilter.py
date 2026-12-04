# -*- coding: utf-8 -*-
"""Choose which categories show in the browser, per server.

Tick the ones you want, GREEN saves. The browser then shows only those (handy when a
server has many countries). No selection = show them all. Saved per server+kind."""

from Screens.Screen import Screen
from Components.ActionMap import ActionMap
from Components.Label import Label

from .help import open_help
from . import _, core
from .net import run_async
from .ui import (T, XCDList, scale_skin, footer, clock, BG, PANEL, TEXT, DIM,
                 ACCENT, SEL, GOLD, C_TEXT, C_DIM, C_GOLD)

_TITLES = {
    "live": _("Live channels"),
    "vod": _("Movies"),
    "series": _("TV series")}


class CategoryFilterScreen(Screen):
    skin = scale_skin("""
    <screen name="XCDCatFilter" position="0,0" size="1920,1080" flags="wfNoBorder" backgroundColor="%(bg)s">
        <widget name="header" position="60,30" size="1200,60" font="Regular;44" foregroundColor="%(text)s" backgroundColor="%(bg)s" transparent="1" />
        <widget name="count" position="760,42" size="1000,40" font="Regular;28" halign="right" noWrap="1" foregroundColor="%(dim)s" backgroundColor="%(bg)s" transparent="1" />
        %(clock)s
        <eLabel position="60,110" size="1800,2" backgroundColor="%(panel)s" />
        <widget name="list" position="60,130" size="1800,780" itemHeight="60" backgroundColor="%(bg)s" backgroundColorSelected="%(sel)s" scrollbarMode="showOnDemand" transparent="1" />
        <widget name="hint" position="60,920" size="1800,50" font="Regular;24" foregroundColor="%(dim)s" backgroundColor="%(bg)s" transparent="1" />
        %(footer)s
    </screen>""" % dict(bg=BG, panel=PANEL, text=TEXT, dim=DIM, accent=ACCENT, sel=SEL, gold=GOLD,
                        clock=clock(), footer=footer()))

    def __init__(self, session, kind):
        Screen.__init__(self, session)
        core.load_keymap()
        self.alive = True
        self.kind = kind
        self.cats = []
        self.selected = set(core.visible_categories(kind))
        self["header"] = Label(
            T(_("Categories to show") + u"  —  " + _TITLES.get(kind, u"")))
        self["count"] = Label("")
        self["list"] = XCDList(font_size=30, item_height=60)
        self["hint"] = Label(
            T(_("OK: tick / untick   YELLOW: all / none   GREEN: save   RED: cancel")))
        self["key_red"] = Label(T(_("Cancel")))
        self["key_green"] = Label(T(_("Save")))
        self["key_yellow"] = Label(T(_("All / none")))
        self["key_blue"] = Label("")
        self["actions"] = ActionMap(["OkCancelActions", "ColorActions", "DirectionActions", "XCDActions"], {
            "ok": self.toggle, "green": self.save, "yellow": self.toggle_all,
            "cancel": self.close_no, "red": self.close_no,
            "help": lambda: open_help(self.session, "lists"),
            "up": lambda: self["list"].move("up"), "down": lambda: self["list"].move("down"),
            "pageUp": lambda: self["list"].move("pageUp"), "pageDown": lambda: self["list"].move("pageDown"),
            "left": lambda: self["list"].move("pageUp"), "right": lambda: self["list"].move("pageDown"),
        }, -1)
        self.onLayoutFinish.append(self._start)
        self.onClose.append(self._closed)

    def _closed(self):
        self.alive = False

    def _start(self):
        self["list"].set_entries([self["list"].entry(
            None, _("Loading categories..."), color=C_DIM)])
        run_async(
            lambda: core.client().categories(
                self.kind),
            callback=self._loaded,
            errback=self._error)

    def _loaded(self, cats):
        if not self.alive:
            return
        self.cats = cats or []
        ids = set(c["id"] for c in self.cats)
        # drop categories gone from the server
        self.selected = set(x for x in self.selected if x in ids)
        self._redraw()

    def _error(self, err):
        if self.alive:
            self["list"].set_entries(
                [self["list"].entry(None, _("Error: %s") % err, color=C_DIM)])

    def _redraw(self, keep_index=True):
        lst = self["list"]
        index = lst.getSelectedIndex() if keep_index and lst.list else 0
        entries = []
        for cat in self.cats:
            on = cat["id"] in self.selected
            entries.append(
                lst.entry(
                    cat,
                    (u"✓   " if on else u"      ") +
                    cat["name"],
                    color=C_TEXT if on else C_DIM))
        if not entries:
            entries = [lst.entry(None, _("No categories"), color=C_DIM)]
        lst.set_entries(entries, index)
        self._update_count()

    def _update_count(self):
        n = len(self.selected)
        total = len(self.cats)
        if n:
            self["count"].setText(T(_("%d of %d shown") % (n, total)))
        else:
            self["count"].setText(T(_("all %d shown") % total))

    def toggle(self):
        cat = self["list"].current()
        if not cat:
            return
        if cat["id"] in self.selected:
            self.selected.discard(cat["id"])
        else:
            self.selected.add(cat["id"])
        self._redraw()

    def toggle_all(self):
        if len(self.selected) >= len(self.cats):
            self.selected.clear()
        else:
            self.selected = set(c["id"] for c in self.cats)
        self._redraw()

    def save(self):
        # all ticked == none ticked == "show all": store empty so new
        # categories appear too
        ids = set() if len(self.selected) >= len(self.cats) else self.selected
        core.save_visible_categories(self.kind, ids)
        self.close(True)

    def close_no(self):
        self.close(False)
