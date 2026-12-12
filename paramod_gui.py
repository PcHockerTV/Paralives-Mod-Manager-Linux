#!/usr/bin/env python3
"""paramod GUI – schlichte Oberfläche für paramod.

Tkinter, weil es bei Python dabei ist (unter Debian/Ubuntu: Paket python3-tk,
Fedora: python3-tkinter, Arch/SteamOS: tk). Keine pip-Abhängigkeiten.
Langsame Dinge (Downloads) laufen in einem Thread, die Oberfläche bleibt bedienbar.
"""
from __future__ import annotations

import queue
import subprocess
import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, simpledialog, ttk
from tkinter import font as tkfont

sys.path.insert(0, str(Path(__file__).resolve().parent))
import paramod as pm  # noqa: E402
import paramod_nexus as nx  # noqa: E402

# Farben: dunkel, ruhig, ein Akzent. Mehr Design passt nicht in die Standardbibliothek.
BG = "#16181d"
SURFACE = "#1f2229"
SURFACE_HI = "#2a2e37"
BORDER = "#323743"
TEXT = "#e6e8ee"
MUTED = "#8b92a3"
ACCENT = "#7c9cff"
ACCENT_HI = "#98b1ff"
OK = "#5fd38d"
WARN = "#f0b35b"
BAD = "#ef6f6f"

KIND_LABEL = {"mod": "Mod", "plugin": "Script (BepInEx)", "framework": "Framework",
              "workshop": "Workshop"}


def open_path(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)
    subprocess.Popen(["xdg-open", str(path)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


class App(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("paramod – Paralives Mod Manager")
        self.geometry("980x780")
        self.minsize(760, 560)
        self.configure(bg=BG)
        self._jobs: queue.Queue = queue.Queue()
        self._busy = False
        self._style()
        self._build()
        self.after(100, self._poll)
        self._state_mtime = self._mtime()
        self.after(2000, self._watch_state)
        self.refresh()
        self.after(300, self._fetch_workshop_titles)

    # ------------------------------------------------------------------ Stil
    def _style(self) -> None:
        s = ttk.Style(self)
        s.theme_use("clam")
        families = set(tkfont.families(self))
        family = next((f for f in ("Inter", "Cantarell", "Noto Sans", "DejaVu Sans") if f in families),
                      tkfont.nametofont("TkDefaultFont").actual()["family"])
        base_font = (family, 10)
        for named in ("TkDefaultFont", "TkTextFont", "TkHeadingFont", "TkMenuFont"):
            tkfont.nametofont(named).configure(family=family, size=10)
        s.configure(".", background=BG, foreground=TEXT, fieldbackground=SURFACE,
                    bordercolor=BORDER, lightcolor=BORDER, darkcolor=BORDER, troughcolor=SURFACE)
        s.configure("TFrame", background=BG)
        s.configure("Card.TFrame", background=SURFACE, relief="flat")
        s.configure("TLabel", background=BG, foreground=TEXT)
        s.configure("Card.TLabel", background=SURFACE)
        s.configure("Muted.TLabel", foreground=MUTED)
        s.configure("CardMuted.TLabel", background=SURFACE, foreground=MUTED)
        s.configure("Title.TLabel", font=(base_font[0], 16, "bold"))
        s.configure("H2.TLabel", background=SURFACE, font=(base_font[0], 12, "bold"))
        for name, color in (("Ok", OK), ("Warn", WARN), ("Bad", BAD)):
            s.configure(f"{name}.TLabel", background=SURFACE, foreground=color)
        s.configure("TButton", background=SURFACE_HI, foreground=TEXT, borderwidth=0,
                    focusthickness=0, padding=(14, 7))
        s.map("TButton", background=[("disabled", SURFACE), ("active", BORDER)],
              foreground=[("disabled", MUTED)])
        s.configure("Accent.TButton", background=ACCENT, foreground="#0e1220")
        s.map("Accent.TButton", background=[("disabled", SURFACE), ("active", ACCENT_HI)])
        s.configure("Tab.TButton", background=BG, foreground=MUTED, padding=(14, 8))
        s.map("Tab.TButton", background=[("active", SURFACE)], foreground=[("active", TEXT)])
        s.configure("TabOn.TButton", background=SURFACE, foreground=TEXT, padding=(14, 8))
        s.configure("Treeview", background=SURFACE, fieldbackground=SURFACE, foreground=TEXT,
                    rowheight=30, borderwidth=0)
        s.map("Treeview", background=[("selected", SURFACE_HI)], foreground=[("selected", TEXT)])
        s.configure("Treeview.Heading", background=BG, foreground=MUTED, borderwidth=0,
                    padding=(8, 6), relief="flat")
        s.map("Treeview.Heading", background=[("active", BG)])
        s.configure("TEntry", fieldbackground=SURFACE_HI, foreground=TEXT, insertcolor=TEXT,
                    padding=6)
        s.configure("Horizontal.TProgressbar", background=ACCENT, troughcolor=SURFACE, thickness=4)
        s.configure("Vertical.TScrollbar", background=SURFACE, troughcolor=BG, arrowcolor=MUTED)

    # ------------------------------------------------------------------ Aufbau
    def _build(self) -> None:
        head = ttk.Frame(self, padding=(20, 16, 20, 8))
        head.pack(fill="x")
        ttk.Label(head, text="paramod", style="Title.TLabel").pack(side="left")
        ttk.Label(head, text=f"  Paralives Mod Manager · v{pm.__version__}",
                  style="Muted.TLabel").pack(side="left", pady=(6, 0))
        self.btn_install = ttk.Button(head, text="＋  Mod installieren", style="Accent.TButton",
                                      command=self.install_mod)
        self.btn_install.pack(side="right")

        tabs = ttk.Frame(self, padding=(16, 0))
        tabs.pack(fill="x")
        self.pages: dict[str, ttk.Frame] = {}
        self.tab_btns: dict[str, ttk.Button] = {}
        for key, label in (("mods", "Mods"), ("loader", "Loader"), ("settings", "Einstellungen")):
            b = ttk.Button(tabs, text=label, style="Tab.TButton", command=lambda k=key: self.show(k))
            b.pack(side="left", padx=(0, 2))
            self.tab_btns[key] = b

        body = ttk.Frame(self, padding=(20, 10, 20, 0))
        body.pack(fill="both", expand=True)
        self.pages["mods"] = self._build_mods(body)
        self.pages["loader"] = self._build_loader(body)
        self.pages["settings"] = self._build_settings(body)

        foot = ttk.Frame(self, padding=(20, 8, 20, 12))
        foot.pack(fill="x")
        self.status = tk.StringVar(value="Bereit. Leider.")
        ttk.Label(foot, textvariable=self.status, style="Muted.TLabel").pack(side="left")
        self.progress = ttk.Progressbar(foot, length=180, mode="determinate")
        self.progress.pack(side="right")
        self.show("mods")

    def show(self, key: str) -> None:
        for k, page in self.pages.items():
            page.pack_forget()
            self.tab_btns[k].configure(style="TabOn.TButton" if k == key else "Tab.TButton")
        self.pages[key].pack(fill="both", expand=True)

    def _card(self, parent, **pack) -> ttk.Frame:
        f = ttk.Frame(parent, style="Card.TFrame", padding=16)
        f.pack(fill="x", pady=(0, 10), **pack)
        return f

    # ------------------------------------------------------------------ Mods
    def _build_mods(self, parent) -> ttk.Frame:
        page = ttk.Frame(parent)
        wrap = ttk.Frame(page, style="Card.TFrame", padding=2)
        wrap.pack(fill="both", expand=True)
        cols = ("status", "name", "kind", "version", "update")
        self.tree = ttk.Treeview(wrap, columns=cols, show="headings", selectmode="extended")
        for c, title, w, stretch in (("status", "", 36, False), ("name", "Name", 340, True),
                                     ("kind", "Typ", 140, False), ("version", "Version", 90, False),
                                     ("update", "Quelle / Update", 220, True)):
            self.tree.heading(c, text=title, anchor="w")
            self.tree.column(c, width=w, stretch=stretch, anchor="w")
        self.tree.tag_configure("off", foreground=MUTED)
        self.tree.tag_configure("ws", foreground=MUTED)
        self.tree.tag_configure("upd", foreground=WARN)
        sb = ttk.Scrollbar(wrap, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        self.tree.bind("<<TreeviewSelect>>", lambda e: self._update_buttons())
        self.tree.bind("<Double-1>", lambda e: self.toggle_selected())
        self.tree.bind("<Button-3>", self._context_menu)
        self.tree.bind("<Delete>", lambda e: self.remove_selected())

        self.empty_hint = ttk.Label(wrap, style="CardMuted.TLabel", justify="center",
                                    text="Noch keine Mods. Oben rechts auf „Mod installieren“.\n"
                                         "Zip, Ordner, .paralives oder .dll gehen.")

        bar = ttk.Frame(page, padding=(0, 10, 0, 0))
        bar.pack(fill="x")
        self.btn_toggle = ttk.Button(bar, text="An / Aus", command=self.toggle_selected)
        self.btn_toggle.pack(side="left")
        self.btn_remove = ttk.Button(bar, text="Entfernen", command=self.remove_selected)
        self.btn_remove.pack(side="left", padx=6)
        self.btn_web = ttk.Button(bar, text="Seite öffnen", command=self.open_selected_page)
        self.btn_web.pack(side="left", padx=(0, 6))
        ttk.Button(bar, text="Mods-Ordner öffnen", command=self.open_mods_dir).pack(side="left")
        self.btn_updates = ttk.Button(bar, text="Nach Updates suchen", command=self.check_updates)
        self.btn_updates.pack(side="right")
        self.btn_get_update = ttk.Button(bar, text="Update holen", style="Accent.TButton",
                                         command=self.get_updates)
        self.btn_get_update.pack(side="right", padx=6)

        self.menu = tk.Menu(self, tearoff=0, bg=SURFACE, fg=TEXT, activebackground=SURFACE_HI,
                            activeforeground=TEXT, bd=0)
        return page

    def refresh(self) -> None:
        try:
            mods = pm.list_mods()
        except Exception as e:  # noqa: BLE001
            mods = []
            self.status.set(f"Konnte Mods nicht lesen: {e}")
        self.tree.delete(*self.tree.get_children())
        self._mods = {m["name"]: m for m in mods}
        for m in mods:
            dot = "●" if m["enabled"] else "○"
            tags = ("ws",) if m["workshop"] else (() if m["enabled"] else ("off",))
            label = m["name"]
            if m["workshop"]:
                dot = "◆"
                label = f"{m['title'] or 'Workshop-Item'}  ·  {m['workshop_id']}"
                upd = "Steam Workshop (Steam updatet)"
            elif m["nexus"]:
                latest = m["nexus"].get("latest")
                if latest:
                    upd = f"Nexus · Update: {latest.get('version') or 'neue Datei'}"
                    tags = tags + ("upd",)
                else:
                    upd = "Nexus · aktuell" if m["nexus"].get("checked_at") else "Nexus · noch nicht geprüft"
            else:
                upd = m["update_url"] or "—"
            self.tree.insert("", "end", iid=m["name"], tags=tags,
                             values=(dot, label, KIND_LABEL.get(m["kind"], m["kind"]),
                                     m["version"] or "", upd))
        if mods:
            self.empty_hint.place_forget()
        else:
            self.empty_hint.place(relx=0.5, rely=0.5, anchor="center")
        self._update_buttons()
        self._refresh_loaders()

    def _selected(self) -> list[dict]:
        return [self._mods[i] for i in self.tree.selection() if i in self._mods]

    def _update_buttons(self) -> None:
        allsel = self._selected()
        sel = [m for m in allsel if not m["workshop"]]
        ws = [m for m in allsel if m["workshop"]]
        toggable = sel
        idle = not self._busy
        self.btn_toggle.configure(state="normal" if (toggable or ws) and idle else "disabled")
        # Nur Workshop markiert: „Entfernen“ heißt dort „Abo kündigen“, weil Steam die Dateien besitzt.
        self.btn_remove.configure(text="Abo kündigen…" if ws and not sel else "Entfernen",
                                  state="normal" if allsel and idle else "disabled")
        self.btn_web.configure(state="normal" if len(allsel) == 1 and (allsel[0]["workshop"] or allsel[0]["nexus"]
                                                                        or allsel[0]["update_url"])
                               else "disabled")
        has_upd = any((m["nexus"] or {}).get("latest") for m in self._mods.values())
        self.btn_get_update.configure(state="normal" if has_upd and idle else "disabled")
        if has_upd:
            self.btn_get_update.pack(side="right", padx=6)
        else:
            self.btn_get_update.pack_forget()
        self.btn_updates.configure(state="normal" if idle else "disabled")

    def install_mod(self) -> None:
        path = filedialog.askopenfilename(
            title="Mod auswählen", initialdir=str(Path.home() / "Downloads"),
            filetypes=[("Mods", "*.zip *.paralives *.dll"), ("Alle Dateien", "*")])
        if not path:
            return
        self._run(f"Installiere {Path(path).name} …",
                  lambda: self._install_and_identify(path),
                  done=lambda name: f"Installiert: {name}",
                  on_error=lambda e: self._maybe_force(path, e))

    def _install_and_identify(self, path: str, force: bool = False) -> str:
        name = pm.install_mod(path, force=force, progress=self._progress)
        if nx.get_key():
            try:  # Zip von Nexus? Dann gleich verknüpfen, damit Updates gefunden werden.
                hit = nx.identify(name)
                if hit:
                    return f"{name} (bei Nexus erkannt: {hit['mod'].get('name')})"
            except pm.ParamodError:
                pass
        return name

    def _maybe_force(self, path: str, err: Exception) -> bool:
        if "gibt's schon" in str(err) and messagebox.askyesno(
                "Schon da", f"{err}\n\nÜberschreiben?", parent=self):
            self._run("Überschreibe …", lambda: self._install_and_identify(path, force=True),
                      done=lambda name: f"Aktualisiert: {name}")
            return True
        return False

    def toggle_selected(self) -> None:
        if any(m["workshop"] for m in self._selected()):
            messagebox.showinfo(
                "Workshop-Mods an/aus",
                "Workshop-Mods schaltest du im Spiel um: Hauptmenü → Mods → Schalter neben der Mod.\n\n"
                "paramod kann das (noch) nicht selbst: Wo das Spiel speichert, welche Mods aus sind, "
                "ist nicht dokumentiert, und Ordner verschieben bringt nichts, weil Steam abonnierte "
                "Mods einfach wieder herunterlädt.\n\nNicht-Workshop-Mods in der Auswahl schalte ich trotzdem um.",
                parent=self)
        sel = [m for m in self._selected() if not m["workshop"]]
        if not sel:
            return
        errors = []
        for m in sel:
            try:
                pm.set_enabled(m["name"], not m["enabled"], kind=m["kind"])
            except pm.ParamodError as e:
                errors.append(str(e))
        self.refresh()
        self.status.set("; ".join(errors) if errors else f"{len(sel)} Mod(s) umgeschaltet.")

    def remove_selected(self) -> None:
        ws = [m for m in self._selected() if m["workshop"]]
        if ws:
            self.unsubscribe(ws)
        sel = [m for m in self._selected() if not m["workshop"]]
        if not sel:
            return
        names = "\n".join(f"• {m['name']}" for m in sel[:12])
        if not messagebox.askyesno("Wirklich löschen?",
                                   f"Diese Mods werden gelöscht, nicht nur deaktiviert:\n\n{names}",
                                   icon="warning", parent=self):
            return
        errors = []
        for m in sel:
            try:
                pm.remove_mod(m["name"], kind=m["kind"])
            except (pm.ParamodError, OSError) as e:
                errors.append(f"{m['name']}: {e}")
        self.refresh()
        self.status.set("; ".join(errors) if errors else f"{len(sel)} Mod(s) entfernt. Weg ist weg.")

    def unsubscribe(self, items: list[dict]) -> None:
        names = "\n".join(f"• {m['title'] or m['workshop_id']}" for m in items[:8])
        if not messagebox.askokcancel(
                "Workshop-Abo kündigen",
                f"{names}\n\nLöschen geht bei Workshop-Mods nur über das Abo: Ich öffne die Workshop-Seite "
                "im Steam-Client, dort auf „Abonniert“ klicken. Steam löscht die Dateien dann selbst.\n"
                "(Oder im Spiel: Hauptmenü → Mods → Mülleimer, das kündigt auch.)",
                parent=self):
            return
        for m in items[:8]:  # mehr Tabs auf einmal will niemand
            pm.open_url(pm.workshop_page(m["workshop_id"]))
        self.status.set("Steam öffnet die Workshop-Seite(n). Kündigen musst du dort selbst klicken.")

    def open_selected_page(self) -> None:
        sel = self._selected()
        if len(sel) != 1:
            return
        m = sel[0]
        if m["workshop"]:
            pm.open_url(pm.workshop_page(m["workshop_id"]))
        elif m["nexus"]:
            pm.open_url(nx.mod_page(m["nexus"]["mod_id"]))
        elif m["update_url"]:
            pm.open_url(m["update_url"])

    def _context_menu(self, event) -> None:
        row = self.tree.identify_row(event.y)
        if not row:
            return
        if row not in self.tree.selection():
            self.tree.selection_set(row)
        m = self._mods.get(row)
        if not m:
            return
        self.menu.delete(0, "end")
        if m["workshop"]:
            self.menu.add_command(label="Workshop-Seite öffnen", command=self.open_selected_page)
            self.menu.add_command(label="Ordner öffnen", command=lambda: open_path(Path(m["path"])))
            self.menu.add_command(label="An / Aus …", command=self.toggle_selected)
            self.menu.add_command(label="Abo kündigen …", command=lambda: self.unsubscribe([m]))
        else:
            self.menu.add_command(label="An / Aus", command=self.toggle_selected)
            if m["nexus"]:
                self.menu.add_command(label="Nexus-Seite öffnen", command=self.open_selected_page)
                if m["nexus"].get("latest"):
                    self.menu.add_command(label="Update holen", command=lambda: self.get_updates([m]))
                self.menu.add_command(label="Nexus-Verknüpfung ändern …", command=lambda: self.link_nexus(m))
            else:
                self.menu.add_command(label="Mit Nexus verknüpfen …", command=lambda: self.link_nexus(m))
            self.menu.add_separator()
            self.menu.add_command(label="Entfernen …", command=self.remove_selected)
        self.menu.tk_popup(event.x_root, event.y_root)

    # ------------------------------------------------------------------ Nexus
    def _need_key(self) -> bool:
        if nx.get_key():
            return False
        if messagebox.askyesno("Nexus-API-Key fehlt",
                               "Für Nexus braucht paramod deinen persönlichen API-Key (kostenlos, "
                               "kein Premium nötig). Zu den Einstellungen?", parent=self):
            self.show("settings")
        return True

    def link_nexus(self, m: dict) -> None:
        if self._need_key():
            return
        ref = simpledialog.askstring("Mit Nexus verknüpfen",
                                     f"Nexus-Link oder Mod-ID für „{m['name']}“:\n"
                                     "z. B. https://www.nexusmods.com/paralives/mods/123", parent=self)
        if ref:
            self._run("Frage Nexus …", lambda: nx.link_mod(m["name"], ref),
                      done=lambda info: f"Verknüpft mit „{info.get('name')}“. Jetzt „Nach Updates suchen“.")

    def check_updates(self) -> None:
        if self._need_key():
            return

        def job():
            for n, meta in pm.load_state()["mods"].items():  # Zips von Nexus nachträglich erkennen
                if not meta.get("nexus") and meta.get("source"):
                    try:
                        nx.identify(n)
                    except pm.ParamodError:
                        pass
            return nx.check_updates(progress=self._progress)

        def done(res):
            if not res:
                return ("Keine Mod mit Nexus verknüpft. Über „Mod Manager Download“ installieren oder "
                        "Rechtsklick → Mit Nexus verknüpfen.")
            n = sum(r["update"] for r in res)
            left = nx.rate_limits.get("X-RL-Daily-Remaining")
            return (f"{n} Update(s) gefunden." if n else f"Alle {len(res)} Nexus-Mods aktuell. Langweilig.") + \
                (f"  (Nexus-Kontingent heute: {left})" if left is not None else "")
        self._run("Suche Updates bei Nexus …", job, done=done)

    def get_updates(self, items: list[dict] | None = None) -> None:
        todo = items or [m for m in self._mods.values() if (m["nexus"] or {}).get("latest")]
        if not todo:
            return
        if nx.is_premium():
            self._run("Lade Updates …", lambda: [nx.update_mod(m["name"], self._progress) for m in todo],
                      done=lambda _: f"{len(todo)} Mod(s) aktualisiert.")
            return
        if nx.nxm_handler() != nx.NXM_DESKTOP and messagebox.askyesno(
                "nxm-Links", "paramod ist noch nicht als Öffner für „Mod Manager Download“-Links "
                "eingetragen. Jetzt eintragen?", parent=self):
            self._register_nxm()
        for m in todo[:8]:
            pm.open_url(nx.update_mod(m["name"]))
        self.status.set("Ohne Premium lädt nur Nexus selbst: im Browser „Mod Manager Download“ klicken, "
                        "paramod installiert dann automatisch.")

    def _register_nxm(self) -> None:
        try:
            old = nx.nxm_handler()
            nx.register_nxm_handler()
            msg = "paramod öffnet jetzt nxm://-Links."
            if old and old != nx.NXM_DESKTOP:
                msg += f" Vorher war {old} zuständig."
            self.status.set(msg)
        except pm.ParamodError as e:
            messagebox.showerror("Hat nicht geklappt", str(e), parent=self)
        self._update_nexus_card()

    def open_mods_dir(self) -> None:
        d = pm.find_mods_dir()
        if d is None:
            messagebox.showinfo("Nicht gefunden", "Mods-Ordner nicht gefunden. Unter "
                                "„Einstellungen“ kannst du ihn selbst setzen.", parent=self)
            return
        open_path(d)

    # ------------------------------------------------------------------ Loader
    def _build_loader(self, parent) -> ttk.Frame:
        page = ttk.Frame(parent)
        top = ttk.Frame(page)
        top.pack(fill="x", pady=(0, 10))
        ttk.Label(top, style="Muted.TLabel", wraplength=640, justify="left",
                  text="Script-Mods brauchen BepInEx im Spielordner. paramod lädt alles direkt von den "
                       "offiziellen GitHub-Releases und installiert BepInEx automatisch mit, sobald du "
                       "einen Script-Mod installierst. Entfernen löscht nur die Loader-Dateien, "
                       "Plugins und Configs bleiben liegen.").pack(side="left", anchor="w")
        self.btn_all = ttk.Button(top, text="Alles Empfohlene installieren", style="Accent.TButton",
                                  command=self.install_all)
        self.btn_all.pack(side="right", anchor="n")
        self.loader_box = ttk.Frame(page)
        self.loader_box.pack(fill="x")

        lc = self._card(page)
        ttk.Label(lc, text="Steam-Startoption (Proton)", style="H2.TLabel").grid(row=0, column=0, sticky="w")
        self.launch_lbl = ttk.Label(lc, text="", style="CardMuted.TLabel")
        self.launch_lbl.grid(row=0, column=1, sticky="e")
        ttk.Label(lc, style="CardMuted.TLabel", wraplength=820, justify="left",
                  text="Ohne diese Zeile lädt Proton BepInEx einfach nicht. Steam → Paralives → "
                       "Eigenschaften → Allgemein → Startoptionen. paramod ändert Steams Config "
                       "absichtlich nicht selbst, das geht schief, während Steam läuft."
                  ).grid(row=1, column=0, columnspan=2, sticky="w", pady=(4, 8))
        e = ttk.Entry(lc, width=60)
        e.insert(0, pm.PROTON_LAUNCH_OPTION)
        e.configure(state="readonly")
        e.grid(row=2, column=0, sticky="we")
        ttk.Button(lc, text="Kopieren", command=self._copy_launch).grid(row=2, column=1, sticky="e", padx=(8, 0))
        lc.columnconfigure(0, weight=1)
        return page

    def _refresh_loaders(self) -> None:
        for w in self.loader_box.winfo_children():
            w.destroy()
        gd = pm.find_game_dir()
        for l in pm.loader_status(gd):
            c = self._card(self.loader_box)
            c.columnconfigure(1, weight=1)
            ttk.Label(c, text=l["title"], style="H2.TLabel").grid(row=0, column=0, sticky="w")
            if l["installed"]:
                txt, st = (f"installiert{' · v' + l['version'] if l['version'] else ''}", "Ok.TLabel")
            else:
                txt, st = ("nicht installiert", "Warn.TLabel")
            ttk.Label(c, text=txt, style=st).grid(row=0, column=1, sticky="w", padx=12)
            btns = ttk.Frame(c, style="Card.TFrame")
            btns.grid(row=0, column=2, rowspan=2, sticky="e")
            ttk.Button(btns, text="Aktualisieren" if l["installed"] else "Installieren",
                       style="TButton" if l["installed"] else "Accent.TButton",
                       state="disabled" if self._busy or not gd else "normal",
                       command=lambda k=l["key"]: self.install_loader(k)).pack(side="left", padx=(0, 6))
            ttk.Button(btns, text="Entfernen", state="normal" if l["managed"] and not self._busy else "disabled",
                       command=lambda k=l["key"]: self.uninstall_loader(k)).pack(side="left")
            note = l["about"]
            if l["installed"] and not l["managed"]:
                note += "\nVon Hand installiert: paramod kann aktualisieren, entfernt aber nur Eigenes."
            ttk.Label(c, text=note, style="CardMuted.TLabel", wraplength=560, justify="left"
                      ).grid(row=1, column=0, columnspan=2, sticky="w", pady=(4, 0))
            ttk.Label(c, text=f"{l['license']} · {l['url'].replace('https://', '')}",
                      style="CardMuted.TLabel").grid(row=2, column=0, columnspan=3, sticky="w", pady=(2, 0))
        missing = [l for l in pm.loader_status(gd) if not l["installed"]]
        self.btn_all.configure(state="normal" if missing and gd and not self._busy else "disabled")
        lo = pm.launch_option_set()
        self.launch_lbl.configure(text={True: "✓ gesetzt", False: "✗ fehlt", None: "Status unbekannt"}[lo],
                                  style={True: "Ok.TLabel", False: "Bad.TLabel", None: "CardMuted.TLabel"}[lo])

    def _progress(self, d: int, t: int) -> None:
        self._jobs.put(("progress", d, t))

    def install_loader(self, key: str) -> None:
        title = pm.LOADERS[key]["title"]
        self._run(f"Lade {title} …", lambda: pm.install_loader(key, progress=self._progress),
                  done=lambda v: f"{title} {v} installiert. Startoption nicht vergessen.")

    def install_all(self) -> None:
        self._run("Lade alles Empfohlene …", lambda: pm.install_recommended(progress=self._progress),
                  done=lambda done: "Installiert: " + (", ".join(done) or "nichts, war schon alles da."))

    def uninstall_loader(self, key: str) -> None:
        if messagebox.askyesno("Loader entfernen?", f"{pm.LOADERS[key]['title']} entfernen? "
                               "Plugins und Configs bleiben liegen.", parent=self):
            self._run("Entferne …", lambda: pm.uninstall_loader(key),
                      done=lambda _: f"{pm.LOADERS[key]['title']} entfernt.")

    def _copy_launch(self) -> None:
        self.clipboard_clear()
        self.clipboard_append(pm.PROTON_LAUNCH_OPTION)
        self.status.set("Startoption kopiert. Jetzt in Steam einfügen, das kann ich dir nicht abnehmen.")

    def _open_game(self) -> None:
        gd = pm.find_game_dir()
        if gd:
            open_path(gd)

    # ------------------------------------------------------------------ Einstellungen
    def _build_settings(self, parent) -> ttk.Frame:
        page = ttk.Frame(parent)
        c = self._card(page)
        c.columnconfigure(1, weight=1)
        ttk.Label(c, text="Pfade", style="H2.TLabel").grid(row=0, column=0, columnspan=3, sticky="w")
        ttk.Label(c, style="CardMuted.TLabel", text="Leer lassen = automatisch erkennen."
                  ).grid(row=1, column=0, columnspan=3, sticky="w", pady=(2, 10))
        settings = pm.load_state()["settings"]
        self.path_vars = {}
        for row, (key, label) in enumerate((("mods_dir", "Mods-Ordner"),
                                            ("game_dir", "Spielordner")), start=2):
            ttk.Label(c, text=label, style="Card.TLabel").grid(row=row, column=0, sticky="w", padx=(0, 12))
            v = tk.StringVar(value=settings.get(key, ""))
            self.path_vars[key] = v
            ttk.Entry(c, textvariable=v).grid(row=row, column=1, sticky="we", pady=4)
            ttk.Button(c, text="…", width=3, command=lambda v=v: self._pick_dir(v)
                       ).grid(row=row, column=2, padx=(8, 0))
        ttk.Button(c, text="Speichern", style="Accent.TButton", command=self._save_settings
                   ).grid(row=4, column=2, sticky="e", pady=(10, 0))

        n = self._card(page)
        n.columnconfigure(1, weight=1)
        ttk.Label(n, text="Nexus Mods", style="H2.TLabel").grid(row=0, column=0, columnspan=3, sticky="w")
        ttk.Label(n, style="CardMuted.TLabel", wraplength=860, justify="left",
                  text="Persönlicher API-Key (kostenlos, ohne Premium) für die Update-Prüfung. Liegt nur "
                       f"lokal in {nx.KEY_FILE} (nur für dich lesbar), nie im Repo. Downloads ohne Premium: "
                       "auf Nexus „Mod Manager Download“ klicken, paramod übernimmt den nxm://-Link."
                  ).grid(row=1, column=0, columnspan=3, sticky="w", pady=(2, 10))
        ttk.Label(n, text="API-Key", style="Card.TLabel").grid(row=2, column=0, sticky="w", padx=(0, 12))
        self.key_var = tk.StringVar(value=nx.get_key() or "")
        ttk.Entry(n, textvariable=self.key_var, show="•").grid(row=2, column=1, sticky="we", pady=4)
        kb = ttk.Frame(n, style="Card.TFrame")
        kb.grid(row=2, column=2, padx=(8, 0))
        ttk.Button(kb, text="Key holen", command=lambda: pm.open_url(nx.KEY_PAGE)).pack(side="left", padx=(0, 6))
        ttk.Button(kb, text="Prüfen & speichern", style="Accent.TButton", command=self._save_key).pack(side="left")
        self.nexus_lbl = ttk.Label(n, style="CardMuted.TLabel", justify="left")
        self.nexus_lbl.grid(row=3, column=0, columnspan=2, sticky="w", pady=(8, 0))
        self.btn_nxm = ttk.Button(n, text="Als nxm://-Handler eintragen", command=self._register_nxm)
        self.btn_nxm.grid(row=3, column=2, sticky="e", pady=(8, 0))
        self._update_nexus_card()

        info = self._card(page)
        self.detect_lbl = ttk.Label(info, style="CardMuted.TLabel", justify="left", wraplength=880)
        self.detect_lbl.pack(anchor="w", fill="x")
        ob = ttk.Frame(info, style="Card.TFrame")
        ob.pack(anchor="e", pady=(10, 0))
        ttk.Button(ob, text="Mods-Ordner öffnen", command=self.open_mods_dir).pack(side="left", padx=(0, 6))
        ttk.Button(ob, text="Spielordner öffnen", command=self._open_game).pack(side="left")
        self._update_detect()
        return page

    def _save_key(self) -> None:
        key = self.key_var.get().strip()
        if not key:
            nx.set_key(None)
            self._update_nexus_card()
            self.status.set("Nexus-Key gelöscht.")
            return

        def job():
            user = nx.validate_key(key)
            nx.set_key(key, user)
            return user
        self._run("Prüfe Key bei Nexus …", job,
                  done=lambda u: f"Key passt: {u.get('name')}, Premium: {'ja' if u.get('is_premium') else 'nein'}.")

    def _update_nexus_card(self) -> None:
        meta = nx._key_meta()
        if nx.get_key():
            who = f"Angemeldet als {meta.get('user')}" if meta.get("user") else "Key gesetzt (noch nicht geprüft)"
            prem = " · Premium" if meta.get("is_premium") else " · ohne Premium"
            line1 = who + (prem if meta.get("user") else "")
        else:
            line1 = "Kein Key gesetzt."
        h = nx.nxm_handler()
        ok = h == nx.NXM_DESKTOP
        line2 = "nxm://-Links: " + ("paramod ✓" if ok else (f"gehen an {h}" if h else "kein Programm eingetragen"))
        self.nexus_lbl.configure(text=f"{line1}\n{line2}")
        self.btn_nxm.configure(text="Neu eintragen" if ok else "Als nxm://-Handler eintragen")

    def _pick_dir(self, var: tk.StringVar) -> None:
        d = filedialog.askdirectory(initialdir=var.get() or str(Path.home()), parent=self)
        if d:
            var.set(d)

    def _save_settings(self) -> None:
        state = pm.load_state()
        for key, v in self.path_vars.items():
            val = v.get().strip()
            if val:
                state["settings"][key] = val
            else:
                state["settings"].pop(key, None)
        pm.save_state(state)
        self._update_detect()
        self.refresh()
        self.status.set("Gespeichert.")

    def _update_detect(self) -> None:
        libs = "\n".join(f"    {p}" for p in pm.steam_libraries()) or "    (keine gefunden)"
        self.detect_lbl.configure(text=f"Erkannt:\n  Mods-Ordner: {pm.find_mods_dir() or '—'}\n"
                                       f"  Spielordner: {pm.find_game_dir() or '—'}\n"
                                       f"  Steam-Bibliotheken:\n{libs}\n"
                                       f"  paramod-Daten: {pm.STATE_DIR}")

    def _mtime(self) -> float:
        try:
            return pm.STATE_FILE.stat().st_mtime
        except OSError:
            return 0.0

    def _watch_state(self) -> None:
        """nxm-Downloads laufen in einem eigenen Prozess (vom Browser gestartet). Liste nachziehen."""
        m = self._mtime()
        if m != self._state_mtime:
            self._state_mtime = m
            if not self._busy:
                self.refresh()
        self.after(2000, self._watch_state)

    def _fetch_workshop_titles(self) -> None:
        ids = [m["workshop_id"] for m in self._mods.values() if m["workshop"] and not m["title"]]
        if ids:
            threading.Thread(target=lambda: pm.workshop_titles(ids), daemon=True).start()
            # Ergebnis landet in state.json, _watch_state zeichnet dann neu.

    # ------------------------------------------------------------------ Hintergrund-Jobs
    def _run(self, msg: str, fn, done=None, on_error=None) -> None:
        if self._busy:
            return
        self._busy = True
        self.status.set(msg)
        self.progress.configure(mode="indeterminate", value=0)
        self.progress.start(12)
        self.btn_install.configure(state="disabled")
        self.btn_all.configure(state="disabled")
        self._update_buttons()
        self._refresh_loaders()

        def worker():
            try:
                self._jobs.put(("ok", fn(), done))
            except Exception as e:  # noqa: BLE001
                self._jobs.put(("err", e, on_error))
        threading.Thread(target=worker, daemon=True).start()

    def _poll(self) -> None:
        try:
            while True:
                item = self._jobs.get_nowait()
                if item[0] == "progress":
                    _, d, t = item
                    if t:
                        self.progress.stop()
                        self.progress.configure(mode="determinate", maximum=t, value=d)
                    continue
                self._busy = False
                self.progress.stop()
                self.progress.configure(mode="determinate", value=0)
                self.btn_install.configure(state="normal")
                kind, val, cb = item
                if kind == "ok":
                    self.status.set(cb(val) if cb else "Fertig.")
                    self.refresh()
                    self._update_nexus_card()
                else:
                    self.refresh()
                    if not (cb and cb(val)):
                        self.status.set(f"Fehler: {val}")
                        messagebox.showerror("Hat nicht geklappt", str(val), parent=self)
        except queue.Empty:
            pass
        self.after(100, self._poll)


def main() -> None:
    try:
        app = App()
    except tk.TclError as e:
        sys.exit(f"GUI konnte nicht starten ({e}). Läuft eine grafische Sitzung?")
    app.mainloop()


if __name__ == "__main__":
    main()
