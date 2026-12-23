import os
import platform
import sys
import tkinter as tk
from tkinter import messagebox

from themes import THEMES
from config.manager import ConfigManager
from ui.sidebar import Sidebar
from ui.pages.apply import ApplyPage
from ui.info import show_info_window
from ui.pages.manage import ManagePage
from ui.pages.manual import ManualPage
from ui.pages.settings import SettingsPage

PAGE_MAP = {
    "apply": ApplyPage,
    "manage": ManagePage,
    "manual": ManualPage,
    "settings": SettingsPage,
}


def _asset(name: str) -> str:
    # Nell'eseguibile PyInstaller estrae i file in una cartella temporanea (_MEIPASS)
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(getattr(sys, "_MEIPASS", root), "assets", name)


class DNSManagerApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.cfg = ConfigManager()
        if self.cfg.theme not in THEMES:
            self.cfg.theme = "dark"
        self.t = THEMES[self.cfg.theme]
        self._active_page = "apply"
        self._info_win = None
        self.page = None
        self.dns_busy = False

        self.title("DNS Manager")
        self._set_icon()
        self.geometry("960x600")
        self.minsize(880, 560)
        self.configure(bg=self.t["sidebar"])

        self._sidebar = Sidebar(self, self.t, self._navigate, self._open_info)
        self._sidebar.pack(side="left", fill="y")

        self._content = tk.Frame(self, bg=self.t["bg"])
        self._content.pack(side="right", fill="both", expand=True)

        self._navigate("apply")

    def _set_icon(self):
        """Icona della finestra principale e di tutte quelle secondarie."""
        try:
            if platform.system() == "Windows":
                self.iconbitmap(default=_asset("icon.ico"))
            else:
                self._icon = tk.PhotoImage(file=_asset("icon.png"))
                self.iconphoto(True, self._icon)
        except tk.TclError:
            pass  # senza icona l'app funziona comunque

    def report_callback_exception(self, exc, val, tb):
        # Nell'eseguibile non c'è una console: senza questo gli errori sarebbero invisibili
        if sys.stderr:
            super().report_callback_exception(exc, val, tb)
        messagebox.showerror("Errore", str(val) or exc.__name__, parent=self)

    # --------------------------------------------------------------------
    # Info

    def _open_info(self):
        if self._info_win and self._info_win.winfo_exists():
            self._info_win.lift()
            return
        self._info_win = show_info_window(self, self.t)

    # --------------------------------------------------------------------
    # Navigazione

    def _navigate(self, key: str):
        self._active_page = key
        self._sidebar.set_active(key)
        for w in self._content.winfo_children():
            w.destroy()
        self.page = PAGE_MAP[key](
            self._content, self.t, self.cfg, refresh_cb=self._on_refresh
        )
        self.page.pack(fill="both", expand=True)

    def _on_refresh(self, new_theme: str | None = None):
        if new_theme:
            if self._info_win and self._info_win.winfo_exists():
                self._info_win.grab_release()
                self._info_win.destroy()
            self._info_win = None

            self.t = THEMES[new_theme]
            self.configure(bg=self.t["sidebar"])
            self._sidebar.destroy()
            self._sidebar = Sidebar(self, self.t, self._navigate, self._open_info)
            # "before": se lo spazio manca deve restringersi il contenuto, non la sidebar
            self._sidebar.pack(side="left", fill="y", before=self._content)
            self._content.configure(bg=self.t["bg"])
        self._navigate(self._active_page)
