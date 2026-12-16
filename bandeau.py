"""Bandeau d'alerte défilant, affiché par-dessus VideoPsalm sur l'écran de projection.

    pythonw bandeau.py            fenêtre de commande (usage normal)
    python bandeau.py --ecrans    liste les écrans détectés

Aucune dépendance : Python 3 et tkinter suffisent.
Le bandeau ne prend jamais le clavier ni la souris : VideoPsalm reste aux commandes.
"""
from __future__ import annotations

import ctypes
import ctypes.wintypes as wt
import json
import os
import sys
import tkinter as tk
from tkinter import ttk, font as tkfont

# --- écrans (Windows) -------------------------------------------------------
try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass

user32 = ctypes.windll.user32


def lister_ecrans() -> list[dict]:
    """Rectangles des écrans, l'écran principal en premier."""
    ecrans = []

    class MONITORINFO(ctypes.Structure):
        _fields_ = [("cbSize", wt.DWORD), ("rcMonitor", wt.RECT),
                    ("rcWork", wt.RECT), ("dwFlags", wt.DWORD)]

    def cb(hmon, _hdc, _rect, _data):
        mi = MONITORINFO()
        mi.cbSize = ctypes.sizeof(MONITORINFO)
        user32.GetMonitorInfoW(hmon, ctypes.byref(mi))
        r = mi.rcMonitor
        ecrans.append({"x": r.left, "y": r.top, "l": r.right - r.left,
                       "h": r.bottom - r.top, "principal": bool(mi.dwFlags & 1)})
        return True

    proto = ctypes.WINFUNCTYPE(ctypes.c_int, wt.HMONITOR, wt.HDC,
                               ctypes.POINTER(wt.RECT), wt.LPARAM)
    user32.EnumDisplayMonitors(None, None, proto(cb), 0)
    ecrans.sort(key=lambda e: not e["principal"])
    return ecrans


def nom_ecran(i: int, e: dict) -> str:
    role = "PC (principal)" if e["principal"] else "projection"
    return f"Écran {i + 1} : {role}, {e['l']}×{e['h']}"


# --- réglages ---------------------------------------------------------------
DOSSIER = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), "vp-bandeau")
FICHIER = os.path.join(DOSSIER, "reglages.json")

STYLES = {
    "Alerte (rouge)": ("#c8102e", "#ffffff"),
    "Information (jaune)": ("#ffc400", "#111111"),
    "Annonce (bleu)": ("#0a5cb8", "#ffffff"),
    "Discret (noir)": ("#111111", "#ffffff"),
}
VITESSES = {"Lente": 2, "Normale": 3, "Rapide": 5}   # pixels par image (60 i/s), × échelle écran

DEFAUT = {
    "modeles": [
        "Les parents de l'enfant ……… sont attendus à l'accueil des enfants.",
        "Le propriétaire du véhicule immatriculé ……… est prié de se présenter à l'accueil.",
        "Merci de mettre vos téléphones en silencieux.",
        "Le culte va commencer dans 5 minutes.",
    ],
    "style": "Alerte (rouge)",
    "vitesse": "Normale",
    "position": "Bas",
    "passages": 3,
    "taille": 9,          # hauteur du bandeau en % de l'écran
    "ecran": -1,          # -1 : premier écran de projection trouvé
}


def charger() -> dict:
    try:
        with open(FICHIER, encoding="utf-8") as f:
            r = json.load(f)
        return {**DEFAUT, **r}
    except Exception:
        return dict(DEFAUT)


def enregistrer(r: dict) -> None:
    try:
        os.makedirs(DOSSIER, exist_ok=True)
        with open(FICHIER, "w", encoding="utf-8") as f:
            json.dump(r, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


# --- le bandeau -------------------------------------------------------------
GWL_EXSTYLE = -20
WS_EX_LAYERED, WS_EX_TRANSPARENT = 0x80000, 0x20
WS_EX_TOOLWINDOW, WS_EX_NOACTIVATE, WS_EX_TOPMOST = 0x80, 0x08000000, 0x8
HWND_TOPMOST = -1
SWP = 0x0001 | 0x0002 | 0x0010  # NOSIZE | NOMOVE | NOACTIVATE


class Bandeau:
    """Fenêtre sans bord, toujours devant, qui ne reçoit ni clic ni clavier."""

    def __init__(self, racine: tk.Tk, fin_cb):
        self.racine = racine
        self.fin_cb = fin_cb
        self.w = tk.Toplevel(racine)
        self.w.withdraw()
        self.w.overrideredirect(True)
        self.w.attributes("-topmost", True)
        self.c = tk.Canvas(self.w, highlightthickness=0, bd=0)
        self.c.pack(fill="both", expand=True)
        self.texte = None
        self.boucle = None
        self.passages_restants = 0
        self.pas = 3
        self.visible = False
        self.w.update_idletasks()
        self._rendre_inerte()

    def _hwnd(self) -> int:
        return int(self.w.wm_frame(), 16)

    def _rendre_inerte(self):
        self.w.attributes("-alpha", 1.0)   # avant : Tk réécrit le style étendu à chaque appel
        h = self._hwnd()
        style = user32.GetWindowLongW(h, GWL_EXSTYLE)
        user32.SetWindowLongW(h, GWL_EXSTYLE, style | WS_EX_LAYERED | WS_EX_TRANSPARENT
                              | WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE | WS_EX_TOPMOST)

    def montrer(self, message: str, ecran: dict, style: str, vitesse: str,
                position: str, passages: int, taille: float):
        self.arreter(silencieux=True)
        fond, encre = STYLES[style]
        h = max(40, int(ecran["h"] * taille / 100))
        y = ecran["y"] if position == "Haut" else ecran["y"] + ecran["h"] - h
        self.w.geometry(f"{ecran['l']}x{h}+{ecran['x']}+{y}")
        self.c.configure(bg=fond, width=ecran["l"], height=h)
        self.c.delete("all")
        police = tkfont.Font(family="Arial", size=-int(h * 0.58), weight="bold")
        self.texte = self.c.create_text(ecran["l"], h // 2, text=message, fill=encre,
                                        font=police, anchor="w")
        self.largeur = ecran["l"]
        self.pas = max(1, round(VITESSES[vitesse] * ecran["h"] / 1080))
        self.passages_restants = passages if passages > 0 else -1   # -1 : sans fin
        self.w.deiconify()
        self._rendre_inerte()
        self._devant()
        self.visible = True
        self._tick()

    def _devant(self):
        user32.SetWindowPos(self._hwnd(), HWND_TOPMOST, 0, 0, 0, 0, SWP)

    def _tick(self):
        if not self.visible:
            return
        self.c.move(self.texte, -self.pas, 0)
        x1, _, x2, _ = self.c.bbox(self.texte)
        if x2 < 0:  # le message est sorti à gauche : un passage de fait
            if self.passages_restants > 0:
                self.passages_restants -= 1
            if self.passages_restants == 0:
                self.arreter()
                return
            self.c.move(self.texte, self.largeur - x1, 0)
            self._devant()  # VideoPsalm a pu repasser devant
        self.boucle = self.racine.after(16, self._tick)

    def arreter(self, silencieux: bool = False):
        self.visible = False
        if self.boucle:
            self.racine.after_cancel(self.boucle)
            self.boucle = None
        self.w.withdraw()
        if not silencieux:
            self.fin_cb()


# --- fenêtre de commande ----------------------------------------------------
class Commande:
    def __init__(self, position_test: str | None = None):
        self.r = charger()
        self.ecrans = lister_ecrans()
        self.racine = tk.Tk()
        self.racine.title("Bandeau d'alerte")
        base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
        try:
            self.racine.iconbitmap(os.path.join(base, "bandeau.ico"))
        except Exception:
            pass
        self.racine.attributes("-topmost", True)
        if position_test:
            self.racine.geometry(position_test)
        self.bandeau = Bandeau(self.racine, self._fini)
        self._construire()
        self.racine.protocol("WM_DELETE_WINDOW", self._quitter)

    def _construire(self):
        R = self.racine
        R.configure(padx=14, pady=12)
        st = ttk.Style(R)
        st.configure("TButton", padding=(14, 8), font=("Segoe UI", 11))
        st.configure("Go.TButton", font=("Segoe UI", 12, "bold"))
        f = ("Segoe UI", 11)

        ttk.Label(R, text="Message", font=("Segoe UI", 11, "bold")).grid(row=0, column=0, sticky="w")
        self.msg = tk.Text(R, height=3, width=60, font=("Segoe UI", 13), wrap="word")
        self.msg.grid(row=1, column=0, columnspan=4, sticky="ew", pady=(2, 8))
        self.msg.bind("<Control-Return>", lambda e: (self.afficher(), "break")[1])

        ttk.Label(R, text="Modèles", font=f).grid(row=2, column=0, sticky="w")
        self.modele = ttk.Combobox(R, values=self.r["modeles"], state="readonly", font=f, width=58)
        self.modele.grid(row=3, column=0, columnspan=3, sticky="ew")
        self.modele.bind("<<ComboboxSelected>>", self._prendre_modele)
        ttk.Button(R, text="Garder comme modèle", command=self._garder).grid(row=3, column=3, padx=(6, 0))

        g = ttk.Frame(R)
        g.grid(row=4, column=0, columnspan=4, sticky="ew", pady=10)
        self.style = self._liste(g, 0, "Couleur", list(STYLES), self.r["style"])
        self.vitesse = self._liste(g, 1, "Vitesse", list(VITESSES), self.r["vitesse"])
        self.position = self._liste(g, 2, "Position", ["Bas", "Haut"], self.r["position"])
        self.passages = self._liste(g, 3, "Passages", ["1", "2", "3", "5", "Sans fin"],
                                    "Sans fin" if self.r["passages"] <= 0 else str(self.r["passages"]))
        noms = [nom_ecran(i, e) for i, e in enumerate(self.ecrans)]
        idx = self.r["ecran"]
        if not (0 <= idx < len(self.ecrans)):
            idx = next((i for i, e in enumerate(self.ecrans) if not e["principal"]), 0)
        ttk.Label(R, text="Écran", font=f).grid(row=5, column=0, sticky="w")
        self.ecran = ttk.Combobox(R, values=noms, state="readonly", font=f, width=40)
        self.ecran.current(idx)
        self.ecran.grid(row=5, column=1, columnspan=3, sticky="ew")
        if len(self.ecrans) < 2:
            ttk.Label(R, text="Un seul écran détecté : vérifiez le câble HDMI (Windows+P, Étendre).",
                      foreground="#c8102e", font=f).grid(row=6, column=0, columnspan=4, sticky="w")

        b = ttk.Frame(R)
        b.grid(row=7, column=0, columnspan=4, sticky="ew", pady=(12, 0))
        self.btn_go = ttk.Button(b, text="Afficher  (Ctrl+Entrée)", style="Go.TButton", command=self.afficher)
        self.btn_go.pack(side="left")
        ttk.Button(b, text="Retirer  (Échap)", command=self.retirer).pack(side="left", padx=8)
        self.etat = ttk.Label(b, text="Bandeau masqué", font=f)
        self.etat.pack(side="right")
        R.bind("<Escape>", lambda e: self.retirer())
        R.columnconfigure(1, weight=1)

    def _liste(self, parent, col, titre, valeurs, val):
        ttk.Label(parent, text=titre, font=("Segoe UI", 11)).grid(row=0, column=col, sticky="w", padx=(0, 10))
        cb = ttk.Combobox(parent, values=valeurs, state="readonly", font=("Segoe UI", 11), width=17)
        cb.set(val if val in valeurs else valeurs[0])
        cb.grid(row=1, column=col, sticky="w", padx=(0, 10))
        return cb

    def _prendre_modele(self, _e=None):
        self.msg.delete("1.0", "end")
        self.msg.insert("1.0", self.modele.get())
        self.msg.focus_set()

    def _garder(self):
        t = self._texte()
        if t and t not in self.r["modeles"]:
            self.r["modeles"].append(t)
            self.modele.configure(values=self.r["modeles"])
            self._sauver()

    def _texte(self) -> str:
        return " ".join(self.msg.get("1.0", "end").split())

    def _sauver(self):
        p = self.passages.get()
        self.r.update(style=self.style.get(), vitesse=self.vitesse.get(), position=self.position.get(),
                      passages=0 if p == "Sans fin" else int(p), ecran=self.ecran.current())
        enregistrer(self.r)

    def afficher(self):
        t = self._texte()
        if not t:
            self.etat.configure(text="Écrivez un message d'abord")
            return
        self._sauver()
        e = self.ecrans[self.ecran.current()]
        self.bandeau.montrer(t, e, self.r["style"], self.r["vitesse"], self.r["position"],
                             self.r["passages"], self.r["taille"])
        self.etat.configure(text="● Bandeau affiché", foreground="#c8102e")

    def retirer(self):
        if self.bandeau.visible:
            self.bandeau.arreter()

    def _fini(self):
        self.etat.configure(text="Bandeau masqué", foreground="")

    def _quitter(self):
        self.bandeau.arreter(silencieux=True)
        self._sauver()
        self.racine.destroy()

    def lancer(self):
        self.racine.mainloop()


if __name__ == "__main__":
    if "--ecrans" in sys.argv:
        for i, e in enumerate(lister_ecrans()):
            print(nom_ecran(i, e), f"à ({e['x']}, {e['y']})")
    else:
        Commande().lancer()
