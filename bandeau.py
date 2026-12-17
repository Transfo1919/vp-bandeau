"""Bandeau d'alerte défilant, affiché par-dessus VideoPsalm sur l'écran de projection.

    pythonw bandeau.py            fenêtre de commande (usage normal)
    python bandeau.py --ecrans    liste les écrans détectés

Dépendance : customtkinter (pip install customtkinter).
Le bandeau ne prend jamais le clavier ni la souris : VideoPsalm reste aux commandes.
"""
from __future__ import annotations

import ctypes
import ctypes.wintypes as wt
import json
import os
import sys
import tkinter as tk
from tkinter import colorchooser, font as tkfont

import customtkinter as ctk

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
    role = "ordinateur" if e["principal"] else "projection"
    return f"Écran {i + 1} ({role}, {e['l']}×{e['h']})"


# --- réglages ---------------------------------------------------------------
DOSSIER = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), "vp-bandeau")
FICHIER = os.path.join(DOSSIER, "reglages.json")

COULEURS = {            # nom affiché : couleur du fond
    "Rouge": "#D62C2C",
    "Orange": "#F28C1E",
    "Jaune": "#FFCC00",
    "Vert": "#2E9E4F",
    "Bleu": "#0A66C2",
    "Violet": "#7A3DB8",
    "Noir": "#111111",
    "Blanc": "#FFFFFF",
}
ANCIENS_STYLES = {"Alerte (rouge)": "#D62C2C", "Information (jaune)": "#FFCC00",
                  "Annonce (bleu)": "#0A66C2", "Discret (noir)": "#111111"}
TAILLES = {"Petit": 7, "Moyen": 9, "Grand": 12}          # hauteur du bandeau, % de l'écran
VITESSES = {"Lente": 2, "Normale": 3, "Rapide": 5}       # pixels par image (60 i/s), × échelle écran
POLICES = {"Moderne": "Segoe UI Semibold", "Lisible": "Verdana", "Classique": "Georgia"}
PASSAGES = {"1": 1, "2": 2, "3": 3, "5": 5, "Sans fin": 0}
POSITIONS = ["En bas", "En haut"]

DEFAUT = {
    "modeles": [
        "Les personnes garées dans l'allée de l'église sont priées de déplacer leur véhicule.",
        "Les membres de la chorale JASPE sont priés de monter à l'étage.",
        "La classe des enfants est ouverte, pour tous les enfants de 6 à 10 ans.",
        "Les parents de l'enfant ……… sont attendus à l'accueil des enfants.",
        "Le propriétaire du véhicule immatriculé ……… est prié de se présenter à l'accueil.",
        "Merci de mettre vos téléphones en silencieux.",
    ],
    "fond": "#D62C2C",
    "taille_nom": "Moyen",
    "vitesse": "Normale",
    "police": "Moderne",
    "position": "En bas",
    "passages": 3,
    "ecran": -1,          # -1 : premier écran de projection trouvé
}


def charger() -> dict:
    try:
        with open(FICHIER, encoding="utf-8") as f:
            r = json.load(f)
    except Exception:
        return dict(DEFAUT)
    # réglages de la première version
    if "style" in r and "fond" not in r:
        r["fond"] = ANCIENS_STYLES.get(r["style"], DEFAUT["fond"])
    if r.get("position") in ("Bas", "Haut"):
        r["position"] = "En bas" if r["position"] == "Bas" else "En haut"
    r = {**DEFAUT, **r}
    for cle, choix in (("taille_nom", TAILLES), ("vitesse", VITESSES), ("police", POLICES)):
        if r[cle] not in choix:
            r[cle] = DEFAUT[cle]
    if r["position"] not in POSITIONS:
        r["position"] = DEFAUT["position"]
    return r


def enregistrer(r: dict) -> None:
    try:
        os.makedirs(DOSSIER, exist_ok=True)
        with open(FICHIER, "w", encoding="utf-8") as f:
            json.dump(r, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


def encre_pour(fond: str) -> str:
    """Texte noir ou blanc, selon ce qui se lit le mieux sur le fond."""
    rr, gg, bb = (int(fond[i:i + 2], 16) for i in (1, 3, 5))
    return "#111111" if 0.299 * rr + 0.587 * gg + 0.114 * bb > 160 else "#FFFFFF"


# --- le bandeau -------------------------------------------------------------
GWL_EXSTYLE = -20
WS_EX_LAYERED, WS_EX_TRANSPARENT = 0x80000, 0x20
WS_EX_TOOLWINDOW, WS_EX_NOACTIVATE, WS_EX_TOPMOST = 0x80, 0x08000000, 0x8
HWND_TOPMOST = -1
SWP = 0x0001 | 0x0002 | 0x0010  # NOSIZE | NOMOVE | NOACTIVATE


class Bandeau:
    """Fenêtre sans bord, toujours devant, qui ne reçoit ni clic ni clavier."""

    def __init__(self, racine: tk.Misc, fin_cb, passage_cb):
        self.racine = racine
        self.fin_cb = fin_cb
        self.passage_cb = passage_cb
        self.w = tk.Toplevel(racine)
        self.w.withdraw()
        self.w.overrideredirect(True)
        self.w.attributes("-topmost", True)
        self.c = tk.Canvas(self.w, highlightthickness=0, bd=0)
        self.c.pack(fill="both", expand=True)
        self.texte = None
        self.boucle = None
        self.passages_total = 0
        self.passages_faits = 0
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

    def montrer(self, message: str, ecran: dict, r: dict):
        self.arreter(silencieux=True)
        fond = r["fond"]
        h = max(40, int(ecran["h"] * TAILLES[r["taille_nom"]] / 100))
        y = ecran["y"] if r["position"] == "En haut" else ecran["y"] + ecran["h"] - h
        self.w.geometry(f"{ecran['l']}x{h}+{ecran['x']}+{y}")
        self.c.configure(bg=fond, width=ecran["l"], height=h)
        self.c.delete("all")
        police = tkfont.Font(family=POLICES[r["police"]], size=-int(h * 0.56), weight="bold")
        self.texte = self.c.create_text(ecran["l"], h // 2, text=message, fill=encre_pour(fond),
                                        font=police, anchor="w")
        self.largeur = ecran["l"]
        self.pas = max(1, round(VITESSES[r["vitesse"]] * ecran["h"] / 1080))
        self.passages_total = r["passages"]          # 0 : sans fin
        self.passages_faits = 0
        self.w.deiconify()
        self._rendre_inerte()
        self._devant()
        self.visible = True
        self.passage_cb(1, self.passages_total)
        self._tick()

    def _devant(self):
        user32.SetWindowPos(self._hwnd(), HWND_TOPMOST, 0, 0, 0, 0, SWP)

    def _tick(self):
        if not self.visible:
            return
        self.c.move(self.texte, -self.pas, 0)
        x1, _, x2, _ = self.c.bbox(self.texte)
        if x2 < 0:  # le message est sorti à gauche : un passage de fait
            self.passages_faits += 1
            if self.passages_total and self.passages_faits >= self.passages_total:
                self.arreter()
                return
            self.c.move(self.texte, self.largeur - x1, 0)
            self._devant()  # VideoPsalm a pu repasser devant
            self.passage_cb(self.passages_faits + 1, self.passages_total)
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
FOND_APP = "#F2F2F7"      # gris clair, comme les réglages de l'iPhone
CARTE = "#FFFFFF"
BLEU = "#007AFF"
ROUGE = "#FF3B30"
TEXTE = "#1C1C1E"
GRIS = "#8E8E93"
SEPARATEUR = "#E5E5EA"
POLICE_UI = "Segoe UI"
TROU = "………"


class Commande:
    def __init__(self, position_test: str | None = None):
        self.r = charger()
        self.ecrans = lister_ecrans()
        ctk.set_appearance_mode("light")
        self.racine = ctk.CTk(fg_color=FOND_APP)
        self.racine.title("Bandeau d'alerte")
        base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
        try:
            self.racine.after(250, lambda: self.racine.iconbitmap(os.path.join(base, "bandeau.ico")))
        except Exception:
            pass
        self.racine.attributes("-topmost", True)
        haut = min(900, self.racine.winfo_screenheight() - 90)
        self.racine.geometry(position_test or f"560x{haut}")
        self.racine.minsize(520, 600)
        self.bandeau = Bandeau(self.racine, self._fini, self._passage)
        self.apercu_x = None
        self._construire()
        self.racine.protocol("WM_DELETE_WINDOW", self._quitter)
        self._animer_apercu()

    # -- petits blocs réutilisés --
    def _f(self, taille=15, gras=False):
        return ctk.CTkFont(family=POLICE_UI, size=taille, weight="bold" if gras else "normal")

    def _titre(self, parent, texte):
        ctk.CTkLabel(parent, text=texte.upper(), font=self._f(12), text_color=GRIS,
                     anchor="w").pack(fill="x", padx=18, pady=(14, 4))

    def _carte(self, parent):
        c = ctk.CTkFrame(parent, fg_color=CARTE, corner_radius=14)
        c.pack(fill="x", padx=12)
        return c

    def _ligne(self, carte, libelle, valeurs, valeur, commande, derniere=False):
        """Une ligne « libellé + boutons à choix », comme dans les réglages de l'iPhone."""
        ligne = ctk.CTkFrame(carte, fg_color="transparent")
        ligne.pack(fill="x", padx=14, pady=(10, 10 if derniere else 0))
        ctk.CTkLabel(ligne, text=libelle, font=self._f(15), text_color=TEXTE,
                     width=90, anchor="w").pack(side="left")
        seg = ctk.CTkSegmentedButton(
            ligne, values=valeurs, font=self._f(14), height=34, corner_radius=9,
            fg_color="#E3E3E8", unselected_color="#E3E3E8", unselected_hover_color="#D6D6DC",
            selected_color=CARTE, selected_hover_color=CARTE, text_color=TEXTE,
            command=lambda v: commande(v))
        seg.set(valeur)
        seg.pack(side="right", fill="x", expand=True, padx=(8, 0))
        if not derniere:
            ctk.CTkFrame(carte, fg_color=SEPARATEUR, height=1).pack(fill="x", padx=(14, 0), pady=(10, 0))
        return seg

    # -- construction --
    def _construire(self):
        R = self.racine
        haut = ctk.CTkFrame(R, fg_color=FOND_APP)
        haut.pack(fill="x")
        ctk.CTkLabel(haut, text="Bandeau d'alerte", font=self._f(26, True),
                     text_color=TEXTE, anchor="w").pack(fill="x", padx=18, pady=(14, 0))

        corps = ctk.CTkScrollableFrame(R, fg_color=FOND_APP, corner_radius=0)
        corps.pack(fill="both", expand=True)
        self.corps = corps

        # Aperçu
        self._titre(corps, "Aperçu")
        carte = self._carte(corps)
        self.apercu = tk.Canvas(carte, height=60, highlightthickness=0, bd=0, bg=self.r["fond"])
        self.apercu.pack(fill="x", padx=12, pady=12)
        self.apercu_texte = self.apercu.create_text(0, 30, anchor="w", text="")
        self._maj_apercu()

        # Message
        self._titre(corps, "Message")
        carte = self._carte(corps)
        self.msg = ctk.CTkTextbox(carte, height=96, font=self._f(17), fg_color=CARTE,
                                  text_color=TEXTE, wrap="word", border_width=0)
        self.msg.pack(fill="x", padx=10, pady=(8, 4))
        self.msg.bind("<KeyRelease>", lambda e: self._maj_apercu())
        self.msg.bind("<Control-Return>", lambda e: (self.afficher(), "break")[1])
        bas = ctk.CTkFrame(carte, fg_color="transparent")
        bas.pack(fill="x", padx=10, pady=(0, 10))
        ctk.CTkButton(bas, text="Effacer", font=self._f(14), width=90, height=32, corner_radius=16,
                      fg_color="#E3E3E8", hover_color="#D6D6DC", text_color=TEXTE,
                      command=self._effacer).pack(side="left")
        ctk.CTkButton(bas, text="＋  Garder dans mes messages", font=self._f(14), height=32,
                      corner_radius=16, fg_color="#E3E3E8", hover_color="#D6D6DC", text_color=BLEU,
                      command=self._garder).pack(side="right")

        # Messages enregistrés
        self._titre(corps, "Mes messages  (toucher pour l'utiliser)")
        self.carte_modeles = self._carte(corps)
        self._remplir_modeles()

        # Couleur
        self._titre(corps, "Couleur")
        carte = self._carte(corps)
        rangee = ctk.CTkFrame(carte, fg_color="transparent")
        rangee.pack(fill="x", padx=10, pady=12)
        self.pastilles = {}
        for nom, hexa in COULEURS.items():
            b = ctk.CTkButton(rangee, text="", width=40, height=40, corner_radius=20,
                              fg_color=hexa, hover_color=hexa, border_width=3,
                              border_color=CARTE, command=lambda h=hexa: self._couleur(h))
            b.pack(side="left", padx=4)
            self.pastilles[hexa] = b
        ctk.CTkButton(rangee, text="Autre…", font=self._f(14), width=70, height=40, corner_radius=20,
                      fg_color="#E3E3E8", hover_color="#D6D6DC", text_color=TEXTE,
                      command=self._autre_couleur).pack(side="left", padx=(8, 0))
        self._marquer_couleur()

        # Apparence
        self._titre(corps, "Apparence")
        carte = self._carte(corps)
        self._ligne(carte, "Taille", list(TAILLES), self.r["taille_nom"],
                    lambda v: self._regler(taille_nom=v))
        self._ligne(carte, "Police", list(POLICES), self.r["police"],
                    lambda v: self._regler(police=v))
        self._ligne(carte, "Vitesse", list(VITESSES), self.r["vitesse"],
                    lambda v: self._regler(vitesse=v))
        self._ligne(carte, "Position", POSITIONS, self.r["position"],
                    lambda v: self._regler(position=v))
        passages = next((k for k, v in PASSAGES.items() if v == self.r["passages"]), "3")
        self._ligne(carte, "Passages", list(PASSAGES), passages,
                    lambda v: self._regler(passages=PASSAGES[v]), derniere=True)

        # Écran
        self._titre(corps, "Écran de projection")
        carte = self._carte(corps)
        noms = [nom_ecran(i, e) for i, e in enumerate(self.ecrans)]
        idx = self.r["ecran"]
        if not (0 <= idx < len(self.ecrans)):
            idx = next((i for i, e in enumerate(self.ecrans) if not e["principal"]), 0)
        self.r["ecran"] = idx
        self.choix_ecran = ctk.CTkOptionMenu(
            carte, values=noms, font=self._f(14), dropdown_font=self._f(14), height=34,
            corner_radius=9, fg_color="#E3E3E8", button_color="#E3E3E8",
            button_hover_color="#D6D6DC", text_color=TEXTE,
            command=lambda v: self._regler(ecran=noms.index(v)))
        self.choix_ecran.set(noms[idx])
        self.choix_ecran.pack(fill="x", padx=14, pady=(12, 6))
        if len(self.ecrans) < 2:
            aide = ("Un seul écran détecté. Vérifiez que le vidéoprojecteur est branché, "
                    "puis appuyez sur Windows + P et choisissez « Étendre ».")
            couleur = ROUGE
        else:
            aide = "Le bandeau s'affiche par-dessus VideoPsalm, sans le gêner."
            couleur = GRIS
        ctk.CTkLabel(carte, text=aide, font=self._f(13), text_color=couleur, wraplength=470,
                     justify="left", anchor="w").pack(fill="x", padx=14, pady=(0, 12))
        ctk.CTkFrame(corps, fg_color=FOND_APP, height=12).pack()

        # Barre d'action, toujours visible
        barre = ctk.CTkFrame(R, fg_color=CARTE, corner_radius=0)
        barre.pack(fill="x", side="bottom")
        ctk.CTkFrame(barre, fg_color=SEPARATEUR, height=1).pack(fill="x")
        self.etat = ctk.CTkLabel(barre, text="Bandeau masqué", font=self._f(14), text_color=GRIS)
        self.etat.pack(pady=(8, 4))
        boutons = ctk.CTkFrame(barre, fg_color="transparent")
        boutons.pack(fill="x", padx=14, pady=(0, 14))
        self.btn_go = ctk.CTkButton(boutons, text="Afficher le bandeau", font=self._f(18, True),
                                    height=54, corner_radius=14, fg_color=BLEU, hover_color="#0066DD",
                                    command=self.afficher)
        self.btn_go.pack(side="left", fill="x", expand=True)
        self.btn_stop = ctk.CTkButton(boutons, text="Retirer", font=self._f(18, True), width=130,
                                      height=54, corner_radius=14, fg_color="#E3E3E8",
                                      hover_color="#D6D6DC", text_color=ROUGE, command=self.retirer)
        self.btn_stop.pack(side="left", padx=(10, 0))
        R.bind("<Escape>", lambda e: self.retirer())

    # -- messages enregistrés --
    def _remplir_modeles(self):
        for w in self.carte_modeles.winfo_children():
            w.destroy()
        if not self.r["modeles"]:
            ctk.CTkLabel(self.carte_modeles, text="Aucun message enregistré.", font=self._f(14),
                         text_color=GRIS).pack(padx=14, pady=12, anchor="w")
            return
        n = len(self.r["modeles"])
        for i, m in enumerate(self.r["modeles"]):
            ligne = ctk.CTkFrame(self.carte_modeles, fg_color="transparent")
            ligne.pack(fill="x", padx=6, pady=(6 if i == 0 else 0, 6 if i == n - 1 else 0))
            court = m if len(m) <= 58 else m[:56].rstrip() + "…"
            ctk.CTkButton(ligne, text=court, font=self._f(14), anchor="w", height=40, corner_radius=10,
                          fg_color="transparent", hover_color="#F2F2F7", text_color=TEXTE,
                          command=lambda t=m: self._prendre_modele(t)).pack(side="left", fill="x",
                                                                            expand=True)
            ctk.CTkButton(ligne, text="✕", font=self._f(14), width=36, height=36, corner_radius=18,
                          fg_color="transparent", hover_color="#FDE7E6", text_color=GRIS,
                          command=lambda t=m: self._supprimer_modele(t)).pack(side="right")
            if i < n - 1:
                ctk.CTkFrame(self.carte_modeles, fg_color=SEPARATEUR, height=1).pack(fill="x", padx=(16, 0))

    def _prendre_modele(self, t):
        tb = self.msg._textbox
        tb.delete("1.0", "end")
        tb.insert("1.0", t)
        tb.focus_set()
        # Le trou à compléter (………) est sélectionné : il suffit de taper par-dessus.
        debut = tb.search(TROU, "1.0", stopindex="end")
        if debut:
            fin = f"{debut}+{len(TROU)}c"
            tb.tag_remove("sel", "1.0", "end")
            tb.tag_add("sel", debut, fin)
            tb.mark_set("insert", fin)
        self._maj_apercu()

    def _supprimer_modele(self, t):
        if t in self.r["modeles"]:
            self.r["modeles"].remove(t)
            enregistrer(self.r)
            self._remplir_modeles()

    def _garder(self):
        t = self._texte()
        if t and t not in self.r["modeles"]:
            self.r["modeles"].append(t)
            enregistrer(self.r)
            self._remplir_modeles()
            self._dire("Message gardé dans « Mes messages »")

    def _effacer(self):
        self.msg.delete("1.0", "end")
        self.msg.focus_set()
        self._maj_apercu()

    # -- réglages --
    def _regler(self, **kv):
        self.r.update(kv)
        enregistrer(self.r)
        self._maj_apercu()

    def _couleur(self, hexa):
        self._regler(fond=hexa)
        self._marquer_couleur()

    def _autre_couleur(self):
        _, hexa = colorchooser.askcolor(self.r["fond"], parent=self.racine, title="Couleur du bandeau")
        if hexa:
            self._couleur(hexa.upper())

    def _marquer_couleur(self):
        for hexa, b in self.pastilles.items():
            choisie = hexa.upper() == self.r["fond"].upper()
            b.configure(border_color=BLEU if choisie else ("#D1D1D6" if hexa == "#FFFFFF" else CARTE))

    # -- aperçu --
    def _maj_apercu(self):
        h = {"Petit": 48, "Moyen": 60, "Grand": 76}[self.r["taille_nom"]]
        t = self._texte() or "Votre message apparaîtra ici"
        self.apercu.configure(bg=self.r["fond"], height=h)
        self.apercu.itemconfigure(
            self.apercu_texte, text=t, fill=encre_pour(self.r["fond"]),
            font=(POLICES[self.r["police"]], -int(h * 0.56), "bold"))
        self.apercu.coords(self.apercu_texte, self.apercu.coords(self.apercu_texte)[0], h // 2)

    def _animer_apercu(self):
        largeur = max(self.apercu.winfo_width(), 100)
        x1, _, x2, _ = self.apercu.bbox(self.apercu_texte) or (0, 0, 0, 0)
        if x2 < 0 or self.apercu_x is None:
            self.apercu.move(self.apercu_texte, largeur - x1, 0)
            self.apercu_x = 0
        else:
            self.apercu.move(self.apercu_texte, -VITESSES[self.r["vitesse"]] * 0.6, 0)
        self.racine.after(16, self._animer_apercu)

    # -- actions --
    def _texte(self) -> str:
        if not hasattr(self, "msg"):      # aperçu dessiné avant la zone de message
            return ""
        return " ".join(self.msg.get("1.0", "end").split())

    def _dire(self, texte, couleur=GRIS):
        self.etat.configure(text=texte, text_color=couleur)

    def afficher(self):
        t = self._texte()
        if not t:
            self._dire("Écrivez d'abord un message", ROUGE)
            self.msg.focus_set()
            return
        if TROU in t:
            self._dire("Complétez les ……… avant d'afficher", ROUGE)
            self._prendre_modele(t)
            return
        enregistrer(self.r)
        e = self.ecrans[self.r["ecran"]] if self.r["ecran"] < len(self.ecrans) else self.ecrans[0]
        self.bandeau.montrer(t, e, self.r)

    def _passage(self, n, total):
        suite = f"passage {n} sur {total}" if total else "en boucle"
        self._dire(f"●  Affiché sur la projection, {suite}", ROUGE)

    def retirer(self):
        if self.bandeau.visible:
            self.bandeau.arreter()

    def _fini(self):
        self._dire("Bandeau masqué")

    def _quitter(self):
        self.bandeau.arreter(silencieux=True)
        enregistrer(self.r)
        self.racine.destroy()

    def lancer(self):
        self.racine.mainloop()


if __name__ == "__main__":
    if "--ecrans" in sys.argv:
        for i, e in enumerate(lister_ecrans()):
            print(nom_ecran(i, e), f"à ({e['x']}, {e['y']})")
    else:
        # --position LxH+X+Y : placer la fenêtre ailleurs (essais hors écran)
        geo = sys.argv[sys.argv.index("--position") + 1] if "--position" in sys.argv else None
        Commande(position_test=geo).lancer()
