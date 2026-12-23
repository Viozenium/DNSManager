import platform
import tkinter as tk
from tkinter import messagebox

from .base import BasePage
from dns.backend import EMPTY, apply_dns, get_current_dns, restore_default

FONT = "Segoe UI"
ICON = "🔄"


class ApplyPage(BasePage):
    def _build(self):
        self._sel = tk.StringVar()
        self._h1("Applica DNS")
        self._sub("Seleziona un server DNS dalla lista e applicalo al sistema")
        self._draw_banner()
        # Prima i pulsanti: se lo spazio manca deve restringersi la lista
        self._draw_buttons()
        self._draw_list()

    # --------------------------------------------------------------------
    # Banner DNS attivi

    def _draw_banner(self):
        t = self.t
        f = self._card(padx=18, pady=12)
        f.pack(fill="x", padx=30, pady=(0, 10))

        header = tk.Frame(f, bg=t["card"])
        header.pack(fill="x")
        tk.Label(
            header,
            text="DNS Attualmente Attivi",
            bg=t["card"],
            fg=t["accent"],
            font=(FONT, 10, "bold"),
        ).pack(side="left", pady=(0, 6))
        tk.Button(
            header,
            text=ICON,
            bg=t["card"],
            fg=t["muted"],
            font=(FONT, 10),
            relief="flat",
            cursor="hand2",
            command=self._load_banner,
        ).pack(side="right")

        dns_row = tk.Frame(f, bg=t["card"])
        dns_row.pack(fill="x")
        self._dns_labels = {}
        for label, key in [("Primario", "primary"), ("Secondario", "secondary")]:
            tk.Label(
                dns_row,
                text=label + ":",
                bg=t["card"],
                fg=t["muted"],
                font=(FONT, 9),
            ).pack(side="left", padx=(0, 4))
            value = tk.Label(
                dns_row, text="…", bg=t["card"], fg=t["muted"], font=(FONT, 11, "bold")
            )
            value.pack(side="left", padx=(0, 24))
            self._dns_labels[key] = value

        self._source_label = tk.Label(
            f, text="Fonte: …", bg=t["card"], fg=t["muted"], font=(FONT, 8)
        )
        self._source_label.pack(anchor="w", pady=(4, 0))
        self._banner_request = 0
        self._load_banner()

    def _load_banner(self):
        self._banner_request += 1
        request = self._banner_request

        def done(info, _error):
            # Una lettura lenta non deve sovrascriverne una più recente
            if not info or request != self._banner_request or not self.winfo_exists():
                return
            for key, label in self._dns_labels.items():
                color = self.t["muted"] if info[key] == EMPTY else self.t["success"]
                label.configure(text=info[key], fg=color)
            self._source_label.configure(text=f"Fonte: {info['source']}")

        self._run_bg(get_current_dns, done)

    def on_dns_changed(self):
        self._load_banner()

    # --------------------------------------------------------------------
    # Lista DNS

    def _draw_list(self):
        t = self.t
        outer = tk.Frame(self, bg=t["bg"])
        outer.pack(fill="both", expand=True, padx=30)

        canvas = tk.Canvas(outer, bg=t["bg"], highlightthickness=0)
        vsb = tk.Scrollbar(outer, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=vsb.set)
        vsb.pack(side="right", fill="y")
        canvas.pack(side="left", fill="both", expand=True)

        inner = tk.Frame(canvas, bg=t["bg"])
        win_id = canvas.create_window((0, 0), window=inner, anchor="nw")

        inner.bind(
            "<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
        )
        canvas.bind(
            "<Configure>",
            lambda e: canvas.itemconfig(win_id, width=canvas.winfo_width()),
        )

        system = platform.system()
        # Su macOS, fino a Tk 8.6, delta è già il numero di righe
        delta_is_lines = system == "Darwin" and tk.TkVersion < 9
        pending = 0

        def _scroll(units):
            bbox = canvas.bbox("all")
            if units and bbox and bbox[3] - bbox[1] > canvas.winfo_height():
                canvas.yview_scroll(units, "units")

        def _on_mousewheel(e):
            nonlocal pending
            if delta_is_lines:
                _scroll(-e.delta)
                return
            # I touchpad inviano frazioni di scatto (120): si accumulano fino a uno intero
            pending += e.delta
            steps = int(pending / 120)
            pending -= steps * 120
            _scroll(-steps)

        wheel_events = {"<MouseWheel>": _on_mousewheel}
        if system == "Linux":
            # Qui la rotellina arriva come pulsanti 4 e 5 (altrove sono i tasti laterali)
            wheel_events["<Button-4>"] = lambda _e: _scroll(-1)
            wheel_events["<Button-5>"] = lambda _e: _scroll(1)

        def _bind_scroll(_e=None):
            for event, handler in wheel_events.items():
                canvas.bind_all(event, handler)

        def _unbind_scroll(_e=None):
            for event in wheel_events:
                canvas.unbind_all(event)

        canvas.bind("<Enter>", _bind_scroll)
        canvas.bind("<Leave>", _unbind_scroll)
        canvas.bind("<Destroy>", _unbind_scroll)

        dns_list = self.cfg.dns_list
        if not dns_list:
            tk.Label(
                inner,
                text="Nessun DNS configurato. Vai su Gestisci Lista.",
                bg=t["bg"],
                fg=t["muted"],
                font=(FONT, 12),
            ).pack(pady=50)
        else:
            for idx, entry in enumerate(dns_list):
                self._dns_row(inner, idx, entry)

    def _dns_row(self, parent, idx: int, entry: dict):
        t = self.t
        f = tk.Frame(parent, bg=t["card"], cursor="hand2")
        f.pack(fill="x", pady=3)

        rb = tk.Radiobutton(
            f,
            variable=self._sel,
            value=str(idx),
            # Il valore predefinito "" coincide con "nessuna scelta" e li mostrerebbe tutti attivi
            tristatevalue="-",
            bg=t["card"],
            activebackground=t["card"],
            # selectcolor è lo sfondo del cerchio, fg il punto della voce scelta
            selectcolor=t["entry_bg"],
            fg=t["accent"],
            activeforeground=t["accent"],
            relief="flat",
        )
        rb.pack(side="left", padx=(14, 6), pady=14)

        info = tk.Frame(f, bg=t["card"])
        info.pack(side="left", fill="x", expand=True, pady=10)
        tk.Label(
            info,
            text=entry["name"],
            bg=t["card"],
            fg=t["fg"],
            font=(FONT, 12, "bold"),
        ).pack(anchor="w")
        sec = entry["secondary"] or EMPTY
        tk.Label(
            info,
            text=f"Primario: {entry['primary']}    Secondario: {sec}",
            bg=t["card"],
            fg=t["muted"],
            font=(FONT, 10),
        ).pack(anchor="w")

        def select(_e=None):
            self._sel.set(str(idx))

        def h_on(_e):
            for w in (f, info, rb, *info.winfo_children()):
                try:
                    w.configure(bg=t["hover"])
                except Exception:
                    pass

        def h_off(_e):
            for w in (f, info, rb, *info.winfo_children()):
                try:
                    w.configure(bg=t["card"])
                except Exception:
                    pass

        for widget in (f, info, *info.winfo_children()):
            widget.bind("<Button-1>", select)
            widget.bind("<Enter>", h_on)
            widget.bind("<Leave>", h_off)

    # --------------------------------------------------------------------
    # Pulsanti

    def _draw_buttons(self):
        bf = tk.Frame(self, bg=self.t["bg"])
        bf.pack(side="bottom", fill="x", padx=30, pady=14)
        self._apply_btn = self._btn(bf, "Applica DNS Selezionato", self._apply)
        self._apply_btn.pack(side="left", padx=(0, 10))
        self._restore_btn = self._btn(
            bf, "Ripristina DNS Default", self._restore, style="secondary"
        )
        self._restore_btn.pack(side="left")

    def _set_busy(self, busy: bool):
        state = "disabled" if busy else "normal"
        self._apply_btn.configure(state=state)
        self._restore_btn.configure(state=state)

    def _apply(self):
        sel = self._sel.get()
        if not sel:
            messagebox.showwarning("Attenzione", "Seleziona un DNS dalla lista.")
            return
        dns_list = self.cfg.dns_list
        idx = int(sel)
        if idx >= len(dns_list):
            messagebox.showwarning("Attenzione", "Seleziona un DNS dalla lista.")
            return
        entry = dns_list[idx]
        primary, secondary = entry["primary"], entry["secondary"]
        self._run_dns(
            lambda: apply_dns(primary, secondary),
            f"DNS applicato!\n\nPrimario: {primary}\nSecondario: {secondary or EMPTY}",
        )

    def _restore(self):
        if not messagebox.askyesno(
            "Ripristina DNS",
            "Ripristinare i DNS automatici (DHCP)? \nIl sistema tornerà ai server della rete.",
        ):
            return

        self._run_dns(restore_default, "DNS ripristinati ai valori automatici (DHCP).")
