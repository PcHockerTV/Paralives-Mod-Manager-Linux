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
from paramod_i18n import t  # noqa: E402
import paramod_nexus as nx  # noqa: E402
import paramod_log as plog  # noqa: E402
import paramod_scan as scan  # noqa: E402

_log = plog.get("gui-tk")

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
        self.title("ParaMod – Paralives Mod Manager")
        self.geometry("980x780")
        self.minsize(760, 560)
        self.configure(bg=BG)
        self._jobs: queue.Queue = queue.Queue()
        pm.confirm_suspicious = self._confirm_suspicious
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
        ttk.Label(head, text=t("  Paralives Mod Manager · v{__version__}", __version__=pm.__version__),
                  style="Muted.TLabel").pack(side="left", pady=(6, 0))
        self.btn_install = ttk.Button(head, text=t("＋  Mod installieren"), style="Accent.TButton",
                                      command=self.install_mod)
        self.btn_install.pack(side="right")

        tabs = ttk.Frame(self, padding=(16, 0))
        tabs.pack(fill="x")
        self.pages: dict[str, ttk.Frame] = {}
        self.tab_btns: dict[str, ttk.Button] = {}
        for key, label in (("mods", "Mods"), ("loader", "Loader"), ("settings", t("Einstellungen"))):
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
        self.status = tk.StringVar(value=t("Bereit. Leider."))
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
        for c, title, w, stretch in (("status", "", 36, False), ("name", t("Name"), 340, True),
                                     ("kind", t("Typ"), 140, False), ("version", "Version", 90, False),
                                     ("update", t("Quelle / Update"), 220, True)):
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
                                    text=t("Noch keine Mods. Oben rechts auf „Mod installieren“.\nZip, Ordner, .paralives oder .dll gehen."))

        bar = ttk.Frame(page, padding=(0, 10, 0, 0))
        bar.pack(fill="x")
        self.btn_toggle = ttk.Button(bar, text=t("An / Aus"), command=self.toggle_selected)
        self.btn_toggle.pack(side="left")
        self.btn_remove = ttk.Button(bar, text=t("Entfernen"), command=self.remove_selected)
        self.btn_remove.pack(side="left", padx=6)
        self.btn_web = ttk.Button(bar, text=t("Seite öffnen"), command=self.open_selected_page)
        self.btn_web.pack(side="left", padx=(0, 6))
        ttk.Button(bar, text=t("Mods-Ordner öffnen"), command=self.open_mods_dir).pack(side="left")
        self.btn_updates = ttk.Button(bar, text=t("Nach Updates suchen"), command=self.check_updates)
        self.btn_updates.pack(side="right")
        self.btn_get_update = ttk.Button(bar, text=t("Update holen"), style="Accent.TButton",
                                         command=self.get_updates)
        self.btn_get_update.pack(side="right", padx=6)

        self.menu = tk.Menu(self, tearoff=0, bg=SURFACE, fg=TEXT, activebackground=SURFACE_HI,
                            activeforeground=TEXT, bd=0)
        return page

    def refresh(self) -> None:
        try:
            mods = pm.list_mods()
        except Exception as e:  # noqa: BLE001
            plog.log_error(e, "Mods lesen", _log)
            mods = []
            self.status.set(t("Konnte Mods nicht lesen: {e}", e=e))
        self.tree.delete(*self.tree.get_children())
        self._mods = {m["name"]: m for m in mods}
        for m in mods:
            dot = "●" if m["enabled"] else "○"
            tags = ("ws",) if m["workshop"] else (() if m["enabled"] else ("off",))
            label = m["name"]
            if m["workshop"]:
                dot = "◆"
                label = f"{m['title'] or t('Workshop-Item')}  ·  {m['workshop_id']}"
                upd = t("Steam Workshop (Steam updatet)")
            elif m["nexus"]:
                latest = m["nexus"].get("latest")
                if latest:
                    upd = t("Nexus · Update: {x0}", x0=latest.get('version') or t('neue Datei'))
                    tags = tags + ("upd",)
                else:
                    upd = t("Nexus · aktuell") if m["nexus"].get("checked_at") else t("Nexus · noch nicht geprüft")
            else:
                upd = m["update_url"] or "—"
            if m.get("label"):
                label = f"{m['label']}  ({m['name'] if not m['workshop'] else m['workshop_id']})"
            self.tree.insert("", "end", iid=m["name"], tags=tags,
                             values=(dot, label, t(KIND_LABEL.get(m["kind"], m["kind"])),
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
        self.btn_remove.configure(text=t("Abo kündigen…") if ws and not sel else t("Entfernen"),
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
            title=t("Mod auswählen"), initialdir=str(Path.home() / "Downloads"),
            filetypes=[("Mods", "*.zip *.paralives *.dll"), (t("Alle Dateien"), "*")])
        if not path:
            return
        self._run(t("Installiere {name} …", name=Path(path).name),
                  lambda: self._install_and_identify(path),
                  done=lambda name: t("Installiert: {name}", name=name),
                  on_error=lambda e: self._maybe_force(path, e))

    def _install_and_identify(self, path: str, force: bool = False) -> str:
        name = pm.install_mod(path, force=force, progress=self._progress)
        if nx.get_key():
            try:  # Zip von Nexus? Dann gleich verknüpfen, damit Updates gefunden werden.
                hit = nx.identify(name)
                if hit:
                    return t("{name} (bei Nexus erkannt: {x0})", name=name, x0=hit['mod'].get('name'))
            except pm.ParamodError:
                pass
        return name

    def _confirm_suspicious(self, err) -> bool:
        """Rückfrage der Mod-Prüfung. Kommt aus dem Job-Thread, Tk darf aber nur der Hauptthread:
        Frage in die Job-Schlange, _poll stellt sie, Job wartet auf die Antwort."""
        req = {"err": err, "answer": False, "ev": threading.Event()}
        if threading.current_thread() is threading.main_thread():
            self._ask_suspicious(req)
        else:
            self._jobs.put(("ask", req, None))
            req["ev"].wait()
        return req["answer"]

    def _ask_suspicious(self, req: dict) -> None:
        err = req["err"]
        req["answer"] = messagebox.askyesno(
            t("Auffällige Dateien"),
            t("„{name}“ enthält Dateien, die in einer Paralives-Mod ungewöhnlich sind:", name=err.source.name)
            + "\n\n" + scan.summary(err.findings) + "\n\n" + scan.disclaimer() + "\n\n"
            + t("Trotzdem installieren?"), icon="warning", default="no", parent=self)
        req["ev"].set()

    def _maybe_force(self, path: str, err: Exception) -> bool:
        if isinstance(err, pm.AlreadyExists) and messagebox.askyesno(
                t("Schon da"), f"{err}\n\nÜberschreiben?", parent=self):
            self._run(t("Überschreibe …"), lambda: self._install_and_identify(path, force=True),
                      done=lambda name: t("Aktualisiert: {name}", name=name))
            return True
        return False

    def toggle_selected(self) -> None:
        if any(m["workshop"] for m in self._selected()):
            messagebox.showinfo(
                t("Workshop-Mods an/aus"),
                t("Workshop-Mods schaltest du im Spiel um: Hauptmenü → Mods → Schalter neben der Mod.\n\nparamod kann das (noch) nicht selbst: Wo das Spiel speichert, welche Mods aus sind, ist nicht dokumentiert, und Ordner verschieben bringt nichts, weil Steam abonnierte Mods einfach wieder herunterlädt.") + "\n\n"
                + t("Nicht-Workshop-Mods in der Auswahl schalte ich trotzdem um."),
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
        self.status.set("; ".join(errors) if errors else t("{x0} Mod(s) umgeschaltet.", x0=len(sel)))

    def remove_selected(self) -> None:
        ws = [m for m in self._selected() if m["workshop"]]
        if ws:
            self.unsubscribe(ws)
        sel = [m for m in self._selected() if not m["workshop"]]
        if not sel:
            return
        names = "\n".join(f"• {m['name']}" for m in sel[:12])
        if not messagebox.askyesno(t("Wirklich löschen?"),
                                   t("Diese Mods werden gelöscht, nicht nur deaktiviert:\n\n{names}", names=names),
                                   icon="warning", parent=self):
            return
        errors = []
        for m in sel:
            try:
                pm.remove_mod(m["name"], kind=m["kind"])
            except (pm.ParamodError, OSError) as e:
                errors.append(f"{m['name']}: {e}")
        self.refresh()
        self.status.set("; ".join(errors) if errors else t("{x0} Mod(s) entfernt. Weg ist weg.", x0=len(sel)))

    def unsubscribe(self, items: list[dict]) -> None:
        names = "\n".join(f"• {m['title'] or m['workshop_id']}" for m in items[:8])
        if not messagebox.askokcancel(
                t("Workshop-Abo kündigen"),
                t("{names}\n\nLöschen geht bei Workshop-Mods nur über das Abo: Ich öffne die Workshop-Seite im Steam-Client, dort auf „Abonniert“ klicken. Steam löscht die Dateien dann selbst.\n(Oder im Spiel: Hauptmenü → Mods → Mülleimer, das kündigt auch.)", names=names),
                parent=self):
            return
        for m in items[:8]:  # mehr Tabs auf einmal will niemand
            pm.open_url(pm.workshop_page(m["workshop_id"]))
        self.status.set(t("Steam öffnet die Workshop-Seite(n). Kündigen musst du dort selbst klicken."))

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
            self.menu.add_command(label=t("Workshop-Seite öffnen"), command=self.open_selected_page)
            self.menu.add_command(label=t("Ordner öffnen"), command=lambda: open_path(Path(m["path"])))
            self.menu.add_command(label=t("An / Aus …"), command=self.toggle_selected)
            self.menu.add_command(label=t("Abo kündigen …"), command=lambda: self.unsubscribe([m]))
        else:
            self.menu.add_command(label=t("An / Aus"), command=self.toggle_selected)
            if m["nexus"]:
                self.menu.add_command(label=t("Nexus-Seite öffnen"), command=self.open_selected_page)
                if m["nexus"].get("latest"):
                    self.menu.add_command(label=t("Update holen"), command=lambda: self.get_updates([m]))
                self.menu.add_command(label=t("Nexus-Verknüpfung ändern …"), command=lambda: self.link_nexus(m))
            else:
                self.menu.add_command(label=t("Mit Nexus verknüpfen …"), command=lambda: self.link_nexus(m))
            self.menu.add_separator()
            self.menu.add_command(label=t("Entfernen …"), command=self.remove_selected)
        self.menu.tk_popup(event.x_root, event.y_root)

    # ------------------------------------------------------------------ Nexus
    def _need_key(self) -> bool:
        if nx.get_key():
            return False
        if messagebox.askyesno(t("Nexus-API-Key fehlt"),
                               t("Für Nexus braucht paramod deinen persönlichen API-Key (kostenlos, kein Premium nötig). Zu den Einstellungen?"), parent=self):
            self.show("settings")
        return True

    def link_nexus(self, m: dict) -> None:
        if self._need_key():
            return
        ref = simpledialog.askstring(t("Mit Nexus verknüpfen"),
                                     t("Nexus-Link oder Mod-ID für „{x0}“:\nz. B. https://www.nexusmods.com/paralives/mods/123", x0=m['name']), parent=self)
        if ref:
            self._run(t("Frage Nexus …"), lambda: nx.link_mod(m["name"], ref),
                      done=lambda info: t("Verknüpft mit „{x0}“. Jetzt „Nach Updates suchen“.", x0=info.get('name')))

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
                return (t("Keine Mod mit Nexus verknüpft. Über „Vortex“ installieren oder Rechtsklick → Mit Nexus verknüpfen."))
            n = sum(r["update"] for r in res)
            left = nx.rate_limits.get("X-RL-Daily-Remaining")
            return (t("{n} Update(s) gefunden.", n=n) if n else t("Alle {x0} Nexus-Mods aktuell. Langweilig.", x0=len(res))) + \
                (t("  (Nexus-Kontingent heute: {left})", left=left) if left is not None else "")
        self._run(t("Suche Updates bei Nexus …"), job, done=done)

    def get_updates(self, items: list[dict] | None = None) -> None:
        todo = items or [m for m in self._mods.values() if (m["nexus"] or {}).get("latest")]
        if not todo:
            return
        if nx.is_premium():
            self._run(t("Lade Updates …"), lambda: [nx.update_mod(m["name"], self._progress) for m in todo],
                      done=lambda _: t("{x0} Mod(s) aktualisiert.", x0=len(todo)))
            return
        if nx.nxm_handler() != nx.NXM_DESKTOP and messagebox.askyesno(
                "nxm-Links", t("paramod ist noch nicht als Öffner für „Vortex“-Links eingetragen. Jetzt eintragen?"), parent=self):
            self._register_nxm()
        for m in todo[:8]:
            pm.open_url(nx.update_mod(m["name"]))
        self.status.set(t("Ohne Premium lädt nur Nexus selbst: im Browser „Vortex“ klicken, paramod installiert dann automatisch."))

    def _register_nxm(self) -> None:
        try:
            old = nx.nxm_handler()
            nx.register_nxm_handler()
            msg = t("paramod öffnet jetzt nxm://-Links.")
            if old and old != nx.NXM_DESKTOP:
                msg += t(" Vorher war {old} zuständig.", old=old)
            self.status.set(msg)
        except pm.ParamodError as e:
            messagebox.showerror(t("Hat nicht geklappt"), str(e), parent=self)
        self._update_nexus_card()

    def open_mods_dir(self) -> None:
        d = pm.find_mods_dir()
        if d is None:
            messagebox.showinfo(t("Nicht gefunden"), t("Mods-Ordner nicht gefunden. Unter „Einstellungen“ kannst du ihn selbst setzen."), parent=self)
            return
        open_path(d)

    # ------------------------------------------------------------------ Loader
    def _build_loader(self, parent) -> ttk.Frame:
        page = ttk.Frame(parent)
        top = ttk.Frame(page)
        top.pack(fill="x", pady=(0, 10))
        ttk.Label(top, style="Muted.TLabel", wraplength=640, justify="left",
                  text=t("Script-Mods brauchen BepInEx im Spielordner. paramod lädt alles direkt von den offiziellen GitHub-Releases und installiert BepInEx automatisch mit, sobald du einen Script-Mod installierst. Entfernen löscht nur die Loader-Dateien, Plugins und Configs bleiben liegen.")).pack(side="left", anchor="w")
        self.btn_all = ttk.Button(top, text=t("Alles Empfohlene installieren"), style="Accent.TButton",
                                  command=self.install_all)
        self.btn_all.pack(side="right", anchor="n")
        self.loader_box = ttk.Frame(page)
        self.loader_box.pack(fill="x")

        lc = self._card(page)
        ttk.Label(lc, text=t("Steam-Startoption (Proton)"), style="H2.TLabel").grid(row=0, column=0, sticky="w")
        self.launch_lbl = ttk.Label(lc, text="", style="CardMuted.TLabel")
        self.launch_lbl.grid(row=0, column=1, sticky="e")
        ttk.Label(lc, style="CardMuted.TLabel", wraplength=820, justify="left",
                  text=t("Ohne diese Zeile lädt Proton BepInEx einfach nicht. Steam → Paralives → Eigenschaften → Allgemein → Startoptionen. paramod ändert Steams Config absichtlich nicht selbst, das geht schief, während Steam läuft.")
                  ).grid(row=1, column=0, columnspan=2, sticky="w", pady=(4, 8))
        e = ttk.Entry(lc, width=60)
        e.insert(0, pm.PROTON_LAUNCH_OPTION)
        e.configure(state="readonly")
        e.grid(row=2, column=0, sticky="we")
        ttk.Button(lc, text=t("Kopieren"), command=self._copy_launch).grid(row=2, column=1, sticky="e", padx=(8, 0))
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
                txt, st = (t("nicht installiert"), "Warn.TLabel")
            ttk.Label(c, text=txt, style=st).grid(row=0, column=1, sticky="w", padx=12)
            btns = ttk.Frame(c, style="Card.TFrame")
            btns.grid(row=0, column=2, rowspan=2, sticky="e")
            ttk.Button(btns, text=t("Aktualisieren") if l["installed"] else t("Installieren"),
                       style="TButton" if l["installed"] else "Accent.TButton",
                       state="disabled" if self._busy or not gd else "normal",
                       command=lambda k=l["key"]: self.install_loader(k)).pack(side="left", padx=(0, 6))
            ttk.Button(btns, text=t("Entfernen"), state="normal" if l["managed"] and not self._busy else "disabled",
                       command=lambda k=l["key"]: self.uninstall_loader(k)).pack(side="left")
            note = t(l["about"])
            if l["installed"] and not l["managed"]:
                note += t("\nVon Hand installiert: paramod kann aktualisieren, entfernt aber nur Eigenes.")
            ttk.Label(c, text=note, style="CardMuted.TLabel", wraplength=560, justify="left"
                      ).grid(row=1, column=0, columnspan=2, sticky="w", pady=(4, 0))
            ttk.Label(c, text=f"{l['license']} · {l['url'].replace('https://', '')}",
                      style="CardMuted.TLabel").grid(row=2, column=0, columnspan=3, sticky="w", pady=(2, 0))
        missing = [l for l in pm.loader_status(gd) if not l["installed"]]
        self.btn_all.configure(state="normal" if missing and gd and not self._busy else "disabled")
        lo = pm.launch_option_set()
        self.launch_lbl.configure(text={True: t("✓ gesetzt"), False: t("✗ fehlt"), None: t("Status unbekannt")}[lo],
                                  style={True: "Ok.TLabel", False: "Bad.TLabel", None: "CardMuted.TLabel"}[lo])

    def _progress(self, d: int, t: int) -> None:
        self._jobs.put(("progress", d, t))

    def install_loader(self, key: str) -> None:
        title = pm.LOADERS[key]["title"]
        self._run(t("Lade {title} …", title=title), lambda: pm.install_loader(key, progress=self._progress),
                  done=lambda v: t("{title} {v} installiert. Startoption nicht vergessen.", title=title, v=v))

    def install_all(self) -> None:
        self._run(t("Lade alles Empfohlene …"), lambda: pm.install_recommended(progress=self._progress),
                  done=lambda done: t("Installiert: ") + (", ".join(done) or t("nichts, war schon alles da.")))

    def uninstall_loader(self, key: str) -> None:
        if messagebox.askyesno(t("Loader entfernen?"), t("{x0} entfernen? Plugins und Configs bleiben liegen.", x0=pm.LOADERS[key]['title']), parent=self):
            self._run(t("Entferne …"), lambda: pm.uninstall_loader(key),
                      done=lambda _: t("{x0} entfernt.", x0=pm.LOADERS[key]['title']))

    def _copy_launch(self) -> None:
        self.clipboard_clear()
        self.clipboard_append(pm.PROTON_LAUNCH_OPTION)
        self.status.set(t("Startoption kopiert. Jetzt in Steam einfügen, das kann ich dir nicht abnehmen."))

    def _open_game(self) -> None:
        gd = pm.find_game_dir()
        if gd:
            open_path(gd)

    # ------------------------------------------------------------------ Einstellungen
    def _build_settings(self, parent) -> ttk.Frame:
        page = ttk.Frame(parent)
        c = self._card(page)
        c.columnconfigure(1, weight=1)
        ttk.Label(c, text=t("Pfade"), style="H2.TLabel").grid(row=0, column=0, columnspan=3, sticky="w")
        ttk.Label(c, style="CardMuted.TLabel", text=t("Leer lassen = automatisch erkennen.")
                  ).grid(row=1, column=0, columnspan=3, sticky="w", pady=(2, 10))
        settings = pm.load_state()["settings"]
        self.path_vars = {}
        for row, (key, label) in enumerate((("mods_dir", "Mods-Ordner"),
                                            ("game_dir", "Spielordner")), start=2):
            ttk.Label(c, text=t(label), style="Card.TLabel").grid(row=row, column=0, sticky="w", padx=(0, 12))
            v = tk.StringVar(value=settings.get(key, ""))
            self.path_vars[key] = v
            ttk.Entry(c, textvariable=v).grid(row=row, column=1, sticky="we", pady=4)
            ttk.Button(c, text="…", width=3, command=lambda v=v: self._pick_dir(v)
                       ).grid(row=row, column=2, padx=(8, 0))
        ttk.Button(c, text=t("Speichern"), style="Accent.TButton", command=self._save_settings
                   ).grid(row=4, column=2, sticky="e", pady=(10, 0))

        n = self._card(page)
        n.columnconfigure(1, weight=1)
        ttk.Label(n, text=t("Nexus Mods"), style="H2.TLabel").grid(row=0, column=0, columnspan=3, sticky="w")
        ttk.Label(n, style="CardMuted.TLabel", wraplength=860, justify="left",
                  text=t("Persönlicher API-Key (kostenlos, ohne Premium) für die Update-Prüfung. Liegt nur lokal in {key_file} (nur für dich lesbar), nie im Repo. Downloads ohne Premium: auf Nexus „Vortex“ klicken, paramod übernimmt den nxm://-Link.", key_file=nx.KEY_FILE)
                  ).grid(row=1, column=0, columnspan=3, sticky="w", pady=(2, 10))
        ttk.Label(n, text="API-Key", style="Card.TLabel").grid(row=2, column=0, sticky="w", padx=(0, 12))
        self.key_var = tk.StringVar(value=nx.get_key() or "")
        ttk.Entry(n, textvariable=self.key_var, show="•").grid(row=2, column=1, sticky="we", pady=4)
        kb = ttk.Frame(n, style="Card.TFrame")
        kb.grid(row=2, column=2, padx=(8, 0))
        ttk.Button(kb, text=t("Key holen"), command=lambda: pm.open_url(nx.KEY_PAGE)).pack(side="left", padx=(0, 6))
        ttk.Button(kb, text=t("Prüfen & speichern"), style="Accent.TButton", command=self._save_key).pack(side="left")
        self.nexus_lbl = ttk.Label(n, style="CardMuted.TLabel", justify="left")
        self.nexus_lbl.grid(row=3, column=0, columnspan=2, sticky="w", pady=(8, 0))
        self.btn_nxm = ttk.Button(n, text=t("Als nxm://-Handler eintragen"), command=self._register_nxm)
        self.btn_nxm.grid(row=3, column=2, sticky="e", pady=(8, 0))
        self._update_nexus_card()

        info = self._card(page)
        self.detect_lbl = ttk.Label(info, style="CardMuted.TLabel", justify="left", wraplength=880)
        self.detect_lbl.pack(anchor="w", fill="x")
        ob = ttk.Frame(info, style="Card.TFrame")
        ob.pack(anchor="e", pady=(10, 0))
        ttk.Button(ob, text=t("Mods-Ordner öffnen"), command=self.open_mods_dir).pack(side="left", padx=(0, 6))
        ttk.Button(ob, text=t("Spielordner öffnen"), command=self._open_game).pack(side="left")
        self._update_detect()
        return page

    def _save_key(self) -> None:
        key = self.key_var.get().strip()
        if not key:
            nx.set_key(None)
            self._update_nexus_card()
            self.status.set(t("Nexus-Key gelöscht."))
            return

        def job():
            user = nx.validate_key(key)
            nx.set_key(key, user)
            return user
        self._run(t("Prüfe Key bei Nexus …"), job,
                  done=lambda u: t("Key passt: {x0}, Premium: {x1}.", x0=u.get('name'), x1=t('ja') if u.get('is_premium') else t('nein')))

    def _update_nexus_card(self) -> None:
        meta = nx._key_meta()
        if nx.get_key():
            who = t("Angemeldet als {x0}", x0=meta.get('user')) if meta.get("user") else t("Key gesetzt (noch nicht geprüft)")
            prem = t(" · Premium") if meta.get("is_premium") else t(" · ohne Premium")
            line1 = who + (prem if meta.get("user") else "")
        else:
            line1 = t("Kein Key gesetzt.")
        h = nx.nxm_handler()
        ok = h == nx.NXM_DESKTOP
        line2 = t("nxm://-Links: ") + (t("paramod ✓") if ok else (t("gehen an {h}", h=h) if h else t("kein Programm eingetragen")))
        self.nexus_lbl.configure(text=f"{line1}\n{line2}")
        self.btn_nxm.configure(text=t("Neu eintragen") if ok else t("Als nxm://-Handler eintragen"))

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
        self.status.set(t("Gespeichert."))

    def _update_detect(self) -> None:
        libs = "\n".join(f"    {p}" for p in pm.steam_libraries()) or t("    (keine gefunden)")
        self.detect_lbl.configure(text=t("Erkannt:\n  Mods-Ordner: {x0}\n  Spielordner: {x1}\n  Steam-Bibliotheken:\n{libs}\n  paramod-Daten: {state_dir}", x0=pm.find_mods_dir() or '—', x1=pm.find_game_dir() or '—', libs=libs, state_dir=pm.STATE_DIR))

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
                plog.log_error(e, "Job", _log)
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
                if item[0] == "ask":  # Rückfrage aus dem Job, der läuft weiter
                    self._ask_suspicious(item[1])
                    continue
                self._busy = False
                self.progress.stop()
                self.progress.configure(mode="determinate", value=0)
                self.btn_install.configure(state="normal")
                kind, val, cb = item
                if kind == "ok":
                    self.status.set(cb(val) if cb else t("Fertig."))
                    self.refresh()
                    self._update_nexus_card()
                else:
                    self.refresh()
                    if isinstance(val, pm.InstallCancelled):
                        self.status.set(str(val))
                    elif not (cb and cb(val)):
                        self.status.set(t("Fehler: {val}", val=val))
                        messagebox.showerror(t("Hat nicht geklappt"), str(val), parent=self)
        except queue.Empty:
            pass
        self.after(100, self._poll)


def _tk_callback_error(exc_type, exc, tb) -> None:
    """Fehler in Tk-Callbacks: Tk druckt sie sonst nur auf stderr, das beim Start per .desktop keiner sieht."""
    _log.critical("Unbehandelter Fehler in Tk-Callback", exc_info=(exc_type, exc, tb))
    messagebox.showerror(t("Hat nicht geklappt"), f"{exc_type.__name__}: {exc}\n\n" + t(
        "Das sieht nach einem Bug aus. Details im Log: {path}\nFür einen Bug-Report: paramod log --report",
        path=plog.LOG_FILE))


def main() -> None:
    plog.setup("gui-tk", pm.__version__)
    try:
        app = App()
        app.report_callback_exception = _tk_callback_error
    except tk.TclError as e:
        plog.log_error(e, "Tk-Start", _log)
        sys.exit(t("GUI konnte nicht starten ({e}). Läuft eine grafische Sitzung?", e=e))
    app.mainloop()


if __name__ == "__main__":
    main()
