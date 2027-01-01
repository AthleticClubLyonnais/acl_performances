"""Records du club en PDF : un fichier pour les hommes, un pour les femmes, un pour les mixtes.

Mise en page paysage (A4), dans l'esprit de la page records.html :
  - une bande verte ACL avec le logo en haut de chaque page (sexe, date), puis un bandeau portant la famille d'épreuves ;
  - une page par famille (sprint, relais, haies, combinées, demi-fond, fond et hors stade, marche, sauts, lancers) ;
  - dans chaque famille, les épreuves par distance croissante, en lignes ; les catégories BE → SE et vétérans (VE) en colonnes ;
  - en vert, le meilleur résultat toutes catégories (relais compris) ; en jaune avec cadre, les records des 3 derniers mois ;
    une étoile pour ce qui est non contrôlé dans SI-FFA ;
  - sous la famille, les records masters détaillés par catégorie (M1 … M7 ; les M0 comptent avec les seniors), seulement pour les épreuves qui en ont ;
  - athlètes écrits « Prénom NOM ».
Les PDF sont produits à partir des mêmes données que la page records.html (jeu de données `data`).
"""

import datetime
import os
import re

from noms_affichage import noms_relais, prenom_nom
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas
from reportlab.platypus import BaseDocTemplate, Flowable, Frame, KeepTogether, PageBreak, PageTemplate, Paragraph, Spacer, Table, TableStyle

ICI = os.path.dirname(os.path.abspath(__file__))
LOGO = os.path.join(ICI, "assets", "logo_acl_blanc.png")          # logo blanc, pour la bande verte
for _nom, _fichier in (("Narrow", "LiberationSansNarrow-Regular.ttf"), ("Narrow-B", "LiberationSansNarrow-Bold.ttf"),
                       ("Sans", "LiberationSans-Regular.ttf"), ("Sans-I", "LiberationSans-Italic.ttf")):
    pdfmetrics.registerFont(TTFont(_nom, os.path.join(ICI, "fonts", _fichier)))       # polices libres (OFL) du dépôt : même rendu partout

VERT, VERT_F, VERT_C = colors.HexColor("#007377"), colors.HexColor("#005a5d"), colors.HexColor("#e0eaea")
MENTHE, SOLEIL, NEW = colors.HexColor("#8fd0c5"), colors.HexColor("#f2b134"), colors.HexColor("#ffe9a8")
GRIS, LIGNE, NOIR = colors.HexColor("#5f6b6d"), colors.HexColor("#d3e0e0"), colors.HexColor("#3a3a36")

SEXES = {0: ("Hommes", "Homme"), 1: ("Femmes", "Femme"), 2: ("Mixtes", "Mixte")}
FICHIERS = {0: "Records-ACL-Hommes.pdf", 1: "Records-ACL-Femmes.pdf", 2: "Records-ACL-Mixtes.pdf"}
# Ordre des familles d'épreuves (une nouvelle page à chaque famille) ; un groupe inconnu du classeur passe en dernier.
ORDRE_GROUPES = ["Sprint", "Sprint - Relais", "Haies", "Epreuves Combinées", "1/2 Fond", "Fond et Hors Stade", "Marche", "Sauts", "Lancers"]
CATS = ["BE", "MI", "CA", "JU", "ES", "SE", "VE"]            # colonnes habituelles ; EA, PO ou toute autre catégorie présente dans les données s'ajoutent
MASTERS = ["M1", "M2", "M3", "M4", "M5", "M6", "M7"]   # M8, M9… s'ajoutent s'il y en a
SOUS_COLONNES = {"SE": ("SE", "M0 inclus"), "VE": ("Masters", "40 ans et +")}
AGES_MASTERS = {f"M{i}": f"{35 + 5 * i}-{39 + 5 * i}" for i in range(12)}
RECENT_MOIS = 3          # « record récent » : établi dans les 3 derniers mois (comme la page web, à régler aussi dans template.html : rcCoupe)
SOUS_TITRE = "Athletic Club du Lyonnais  ·  Athletic Club Dardilly  ·  Athletic Club Meyzieu  ·  Athletic Club Tassin"
LEGENDE = f"* non contrôlé dans SI-FFA  ·  cadre jaune : record battu dans les {RECENT_MOIS} derniers mois  ·  fond vert : meilleur résultat toutes catégories"
_MASTER = re.compile(r"^M\d")
_DISCIPLINES = ["Hauteur", "Perche", "Longueur", "Triple", "Poids", "Disque", "Marteau", "Javelot"]


# ───────────────────────── noms, dates, tri ─────────────────────────

def _mois(date):
    """'2019-06' -> '06/2019' ; année seule inchangée."""
    m = re.match(r"^(\d{4})-(\d{2})", date or "")
    return f"{m.group(2)}/{m.group(1)}" if m else (date or "")


def coupe(data):
    """Date (AAAAMMJJ) avant laquelle un record n'est plus « récent » : RECENT_MOIS avant la dernière date des données."""
    dernier = int(data.get("last") or 0) or int(data["built"].replace("-", ""))
    y, m, d = dernier // 10000, dernier // 100 % 100 - RECENT_MOIS, dernier % 100
    while m < 1:
        m, y = m + 12, y - 1
    fin = (datetime.date(y + (m == 12), m % 12 + 1, 1) - datetime.timedelta(days=1)).day
    return y * 10000 + m * 100 + min(d, fin)


def _date_num(r):
    """Date du record en AAAAMMJJ : exacte si connue, sinon fin du mois ; 0 si inconnue (même règle que la page web)."""
    m = re.match(r"^(\d{2})/(\d{2})/(\d{4})$", str(r[9] or ""))
    if m:
        return int(m.group(3)) * 10000 + int(m.group(2)) * 100 + int(m.group(1))
    q = re.match(r"^(\d{4})-(\d{2})", str(r[6] or ""))
    return int(q.group(1)) * 10000 + int(q.group(2)) * 100 + 31 if q else 0


def _distance_m(n):
    if re.search(r"24\s*heures", n, re.I):
        return 200000                                                  # 24 h : après le 100 km
    if re.search(r"marathon", n, re.I):
        return 21097 if "1/2" in n else 42195
    if re.search(r"heure", n, re.I):
        return 12000 if re.search(r"marche", n, re.I) else 15000
    m = re.search(r"(\d+(?:[.,]\d+)?)\s*(km|m)\b", re.sub(r"(\d)\s+(?=\d)", r"\1", n), re.I)
    return float(m.group(1).replace(",", ".")) * (1000 if m.group(2).lower() == "km" else 1) if m else 0


def _longueur_relais(n):
    n = n.lower()
    if "ekiden" in n:
        return 42195
    m = re.search(r"(\d+)\s*x\s*(\d[\d\s]*)\s*m", n)
    if m:
        return int(m.group(1)) * int(re.sub(r"\s", "", m.group(2)))
    m = re.search(r"(\d+)\s*x\s*1\s*tour", n)
    if m:
        return int(m.group(1)) * 200
    ds = re.findall(r"\d+(?=\s*m?\s*[-)])|\d+(?=m\b)", n)                # relais medley : somme des tronçons
    return sum(int(x) for x in ds) if ds else 99999


def _nb_epreuves(n):
    n = n.lower()
    for k, mot in ((3, "tri"), (4, "tetra"), (4, "tétra"), (5, "penta"), (6, "hexa"), (7, "hepta"), (8, "octa"), (9, "enn"), (10, "déca"), (10, "deca")):
        if mot in n:
            return k
    return 99


def cle_epreuve(nom, groupe, relais):
    """Ordre des épreuves dans une famille, comme sur la page web : distance croissante (plein air avant salle, puis hauteur de haie),
    relais par longueur totale, combinées par nombre d'épreuves, sauts et lancers par discipline puis poids d'engin."""
    salle = 1 if re.search(r"salle" if (relais or groupe == "Epreuves Combinées") else r"salle|piste courte", nom, re.I) else 0
    if relais:
        return (_longueur_relais(nom), salle, 0, 0, nom)
    if groupe == "Epreuves Combinées":
        return (_nb_epreuves(nom), salle, 0, 0, nom)
    d = next((i for i, x in enumerate(_DISCIPLINES) if nom.startswith(x)), 0)
    par = re.search(r"\((\d+(?:\.\d+)?)", nom)
    return (d, _distance_m(nom), salle, float(par.group(1)) if par else 0, nom)


def _rang_groupe(nom):
    """Position du groupe dans ORDRE_GROUPES (insensible à la casse et aux espaces) ; les inconnus viennent après."""
    cle = re.sub(r"\s+", " ", (nom or "").strip()).casefold()
    for i, g in enumerate(ORDRE_GROUPES):
        if cle == g.casefold():
            return i
    return len(ORDRE_GROUPES)


def groupes(data, sexe):
    """{groupe: {épreuve: [lignes]}} pour un sexe : groupes dans l'ordre d'ORDRE_GROUPES, épreuves par distance croissante.
    Les lignes masters (M1…) sont incluses ; elles sont présentées à part, sous leur famille."""
    out = {}
    for r in data["recall"]:
        if r[2] == sexe:
            out.setdefault(r[0], {}).setdefault(r[1], []).append(r)
    res = {}
    for g in sorted(out, key=_rang_groupe):                   # tri stable : les groupes inconnus gardent l'ordre du classeur
        evs = out[g]
        res[g] = dict(sorted(evs.items(), key=lambda kv: cle_epreuve(kv[0], g, any(x[10] for x in kv[1]))))
    return res


def colonnes(data, sexe):
    """(catégories, masters) à présenter pour ce sexe : colonnes habituelles + celles que les données ajoutent."""
    cats = {r[3] for r in data["recall"] if r[2] == sexe and r[3]}
    ordre = ["EA", "PO"] + CATS
    autres = sorted(c for c in cats if not _MASTER.match(c) and c not in ordre)
    masters = sorted((c for c in cats if _MASTER.match(c)), key=lambda c: int(c[1:]))
    return [c for c in ordre if c in CATS or c in cats] + autres, MASTERS + [c for c in masters if c not in MASTERS]


def meilleur(rows):
    """Valeur du meilleur résultat toutes catégories d'une épreuve (relais compris) ; None si aucune valeur."""
    vals = [(r[12], r[13]) for r in rows if r[12] is not None]
    if not vals:
        return None
    return min(v for v, _ in vals) if vals[0][1] else max(v for v, _ in vals)


# ───────────────────────── mise en page ─────────────────────────

S_PERF = ParagraphStyle("perf", fontName="Narrow-B", fontSize=10.5, leading=11.5, alignment=1)
S_ATH = ParagraphStyle("ath", fontName="Sans", fontSize=6.6, leading=7.6, alignment=1, textColor=GRIS)
S_DAT = ParagraphStyle("dat", fontName="Sans", fontSize=6.2, leading=7.2, alignment=1, textColor=GRIS)
S_EV = ParagraphStyle("ev", fontName="Narrow-B", fontSize=10, leading=11)
S_TH = ParagraphStyle("th", fontName="Narrow-B", fontSize=10.5, leading=11, alignment=1, textColor=VERT_F)
S_TH2 = ParagraphStyle("th2", fontName="Narrow", fontSize=7, leading=8, alignment=1, textColor=GRIS)
S_SEP = ParagraphStyle("sep", fontName="Narrow-B", fontSize=10, leading=11, textColor=VERT_F)
S_VIDE = ParagraphStyle("vide", fontName="Narrow", fontSize=9, alignment=1, textColor=colors.HexColor("#b7c3c3"))


def _cellule(r, top, recent):
    etoile = " *" if (r[8] == "n" or r[15]) else ""
    lieu = f" · {r[7].title()}" if r[7] else ""
    perf, ath, dat = S_PERF, S_ATH, S_DAT
    if top:
        perf = ParagraphStyle("perf-t", parent=S_PERF, textColor=colors.white)
        ath = ParagraphStyle("ath-t", parent=S_ATH, textColor=colors.HexColor("#d7efea"))
        dat = ParagraphStyle("dat-t", parent=S_DAT, textColor=SOLEIL if recent else colors.HexColor("#d7efea"))
    elif recent:
        dat = ParagraphStyle("dat-n", parent=S_DAT, textColor=NOIR)
    equipe = noms_relais(r[5], maxi=110) if r[10] else prenom_nom(r[5])
    return [Paragraph(f"{r[4]}{etoile}", perf), Paragraph(equipe, ath), Paragraph(f"{_mois(r[6])}{lieu}", dat)]


def _tableau(evs, colonnes, entetes, lab, larg, cut, vert=True):
    """Une grille épreuves × catégories. `vert` : colore le meilleur résultat toutes catégories (pas pour les masters)."""
    lignes = [[""] + [[Paragraph(c, S_TH)] + ([Paragraph(sub, S_TH2)] if sub else []) for c, sub in entetes]]
    style = [("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("LINEBELOW", (0, 0), (-1, 0), 2.2, VERT), ("LINEBELOW", (0, 1), (-1, -1), 0.4, LIGNE),
             ("TOPPADDING", (0, 1), (-1, -1), 2.5), ("BOTTOMPADDING", (0, 1), (-1, -1), 2.5), ("LEFTPADDING", (0, 0), (-1, -1), 2),
             ("RIGHTPADDING", (0, 0), (-1, -1), 2), ("LINEAFTER", (0, 0), (0, -1), 0.4, LIGNE)]
    n = 0
    for i, (ev, rows) in enumerate(evs.items(), start=1):
        best = meilleur(rows) if vert else None
        ligne = [Paragraph(ev, S_EV)]
        for j, c in enumerate(colonnes, start=1):
            r = next((x for x in rows if x[3] == c), None)
            if r is None:
                ligne.append(Paragraph("–", S_VIDE))
                continue
            n += 1
            top = best is not None and r[12] is not None and abs(r[12] - best) < 1e-9
            recent = _date_num(r) > cut
            ligne.append(_cellule(r, top, recent))
            if top:
                style.append(("BACKGROUND", (j, i), (j, i), VERT))
            elif recent:
                style += [("BACKGROUND", (j, i), (j, i), NEW), ("BOX", (j, i), (j, i), 1.2, SOLEIL)]
            if top and recent:
                style.append(("BOX", (j, i), (j, i), 1.4, SOLEIL))
        lignes.append(ligne)
    t = Table(lignes, colWidths=[lab] + [larg] * len(colonnes), repeatRows=1)
    t.setStyle(TableStyle(style))
    return t, n


class _Marqueur(Flowable):
    """Invisible : note la famille d'épreuves courante, pour le bandeau de la page (y compris les pages de suite)."""

    def __init__(self, famille):
        super().__init__()
        self.famille = famille

    def wrap(self, *a):
        return 0, 0

    def draw(self):
        self.canv._famille = self.famille


class _Page(canvas.Canvas):
    """Bande ACL (logo, sexe, date), bandeau de la famille et pied de page « n / N » sur chaque page."""

    libelle = ""
    date = ""
    pied = ""

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self._pages = []
        self._famille = ""

    def showPage(self):
        self._pages.append(dict(self.__dict__))
        self._startPage()

    def _entete(self, famille):
        larg, haut = landscape(A4)
        self.setFillColor(VERT)
        self.rect(0, haut - 22 * mm, larg, 22 * mm, stroke=0, fill=1)
        self.setFillColor(SOLEIL)
        self.rect(0, haut - 23.6 * mm, larg, 1.6 * mm, stroke=0, fill=1)
        h = 15 * mm
        lw = h * 480 / 229
        self.drawImage(LOGO, 12 * mm, haut - 18.5 * mm, width=lw, height=h, mask="auto")
        x = 12 * mm + lw + 8 * mm
        self.setFillColor(colors.white)
        self.setFont("Narrow-B", 21)
        self.drawString(x, haut - 12 * mm, "RECORDS DU CLUB")
        self.drawRightString(larg - 12 * mm, haut - 12 * mm, self.libelle.upper())
        self.setFillColor(MENTHE)
        self.setFont("Narrow", 10)
        self.drawString(x, haut - 17.5 * mm, SOUS_TITRE)
        self.drawRightString(larg - 12 * mm, haut - 17.5 * mm, f"Records au {self.date}")
        self.setFillColor(VERT_C)
        self.rect(0, haut - 32 * mm, larg, 8.4 * mm, stroke=0, fill=1)
        self.setFillColor(VERT_F)
        self.setFont("Narrow-B", 13)
        self.drawString(12 * mm, haut - 29.6 * mm, (famille or "").upper())

    def save(self):
        total = len(self._pages)
        larg = landscape(A4)[0]
        for p in self._pages:
            self.__dict__.update(p)
            self._entete(self._famille)
            self.setFont("Sans", 7)
            self.setFillColor(GRIS)
            self.drawString(12 * mm, 7 * mm, self.pied)
            self.drawString(48 * mm, 7 * mm, LEGENDE)
            self.drawRightString(larg - 12 * mm, 7 * mm, f"{self._pageNumber} / {total}")
            super().showPage()
        super().save()


def ecrire_pdf(data, sexe, chemin):
    """Écrit le PDF des records d'un sexe ; renvoie le nombre de records, 0 (et aucun fichier) s'il n'y en a pas."""
    g = groupes(data, sexe)
    if not g:
        return 0
    cut = coupe(data)
    cats, masters_cols = colonnes(data, sexe)
    larg = landscape(A4)[0] - 24 * mm
    lab = 34 * mm
    story, n, premier = [], 0, True
    for groupe, evs in g.items():
        principaux = {e: [r for r in rows if not _MASTER.match(r[3] or "")] for e, rows in evs.items()}
        principaux = {e: rows for e, rows in principaux.items() if rows}
        masters = {e: [r for r in rows if _MASTER.match(r[3] or "")] for e, rows in evs.items()}
        masters = {e: rows for e, rows in masters.items() if rows}
        if not premier:
            story.append(PageBreak())
        premier = False
        story.append(_Marqueur(groupe))
        if principaux:
            t, k = _tableau(principaux, cats, [(SOUS_COLONNES.get(c, (c, ""))) for c in cats], lab, (larg - lab) / len(cats), cut)
            story.append(t)
            n += k
        if masters:                      # masters détaillés par catégorie, juste sous la famille concernée
            t, k = _tableau(masters, masters_cols, [(m, AGES_MASTERS.get(m, "")) for m in masters_cols], lab, (larg - lab) / len(masters_cols), cut, vert=False)
            story += [Spacer(1, 4 * mm), KeepTogether([Paragraph("Masters - Détail", S_SEP), Spacer(1, 1 * mm), t])]
            n += k
    os.makedirs(os.path.dirname(os.path.abspath(chemin)), exist_ok=True)
    doc = BaseDocTemplate(chemin, pagesize=landscape(A4), leftMargin=12 * mm, rightMargin=12 * mm, topMargin=37 * mm, bottomMargin=13 * mm,
                          title=f"Records du club – {SEXES[sexe][0]}", author="Athletic Club du Lyonnais")
    doc.addPageTemplates([PageTemplate(id="p", frames=[Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height, 0, 0, 0, 0)])])
    built = datetime.date.fromisoformat(data["built"])

    class Page(_Page):
        libelle, date, pied = SEXES[sexe][0], f"{built:%d/%m/%Y}", f"ACL : {built:%d/%m/%Y}"

    doc.build(story, canvasmaker=Page)
    return n


def ecrire_tous(data, dossier):
    """Les trois PDF ; renvoie {nom de fichier: nombre de records} pour ceux qui existent."""
    return {FICHIERS[s]: k for s in SEXES if (k := ecrire_pdf(data, s, os.path.join(dossier, FICHIERS[s])))}
