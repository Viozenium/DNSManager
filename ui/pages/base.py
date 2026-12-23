import queue
import threading
import tkinter as tk
from tkinter import messagebox

from dns.backend import PERMISSION_MESSAGE

FONT = "Segoe UI"


class BasePage(tk.Frame):

    def __init__(self, parent, t: dict, cfg, refresh_cb=None):
        super().__init__(parent, bg=t["bg"])
        self.t = t
        self.cfg = cfg
        self.refresh_cb = refresh_cb
        self.app = self.winfo_toplevel()
        self._build()
        if self.app.dns_busy:
            self._set_busy(True)

    def _build(self):
        raise NotImplementedError

    def _set_busy(self, busy: bool):
        """Abilita/disabilita i comandi che modificano i DNS (se la pagina ne ha)."""

    def on_dns_changed(self):
        """Chiamato sulla pagina visibile quando i DNS di sistema sono stati modificati."""

    # --------------------------------------------------------------------
    # Esecuzione asincrona (evita di bloccare la UI durante le chiamate di sistema)

    def _run_bg(self, work, on_done):
        # Si passa dalla finestra principale: la pagina può essere chiusa nel frattempo
        app = self.app
        outcome = queue.SimpleQueue()

        def runner():
            try:
                outcome.put((work(), None))
            except Exception as e:
                outcome.put((None, e))

        # È la UI a controllare l'esito: chiamare Tk dal thread fallisce se il
        # mainloop non è ancora partito (avvio lento) e il risultato andrebbe perso
        def poll():
            try:
                result, error = outcome.get_nowait()
            except queue.Empty:
                app.after(30, poll)
                return
            on_done(result, error)

        threading.Thread(target=runner, daemon=True).start()
        app.after(10, poll)

    def _run_dns(self, work, success_text: str):
        """Esegue una modifica ai DNS (una sola alla volta) e ne mostra sempre l'esito."""
        app = self.app
        if app.dns_busy:
            return

        def done(warnings, error):
            app.dns_busy = False
            # La pagina visibile può non essere più quella che ha avviato l'operazione
            app.page._set_busy(False)
            app.page.on_dns_changed()
            if isinstance(error, PermissionError):
                messagebox.showerror("Permessi", PERMISSION_MESSAGE, parent=app)
            elif error is not None:
                messagebox.showerror("Errore", str(error), parent=app)
            elif warnings:
                messagebox.showwarning(
                    "Completato con avvisi",
                    "\n\n".join([success_text, *warnings]),
                    parent=app,
                )
            else:
                messagebox.showinfo("Successo", success_text, parent=app)

        app.dns_busy = True
        self._set_busy(True)
        self._run_bg(work, done)

    # --------------------------------------------------------------------
    # Helper UI

    def _h1(self, text: str):
        tk.Label(
            self,
            text=text,
            bg=self.t["bg"],
            fg=self.t["fg"],
            font=(FONT, 18, "bold"),
        ).pack(anchor="w", padx=30, pady=(26, 3))

    def _sub(self, text: str):
        tk.Label(
            self, text=text, bg=self.t["bg"], fg=self.t["muted"], font=(FONT, 10)
        ).pack(anchor="w", padx=30, pady=(0, 14))

    def _card(self, parent=None, **kw) -> tk.Frame:
        return tk.Frame(parent or self, bg=self.t["card"], **kw)

    def _btn(self, parent, text: str, command, style="accent", **kw) -> tk.Button:
        t = self.t
        colors = {
            "accent": (t["accent"], t["accent_fg"]),
            "danger": (t["danger"], "#ffffff"),
            "secondary": (t["btn_2"], t["btn_2_fg"]),
        }
        bg, fg = colors.get(style, colors["accent"])
        return tk.Button(
            parent,
            text=text,
            bg=bg,
            fg=fg,
            font=(FONT, 10, "bold"),
            relief="flat",
            padx=16,
            pady=9,
            cursor="hand2",
            command=command,
            **kw,
        )
