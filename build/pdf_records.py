"""Records du club en PDF : un fichier pour les hommes, un pour les femmes, un pour les mixtes.

Mise en page des PDF historiques du club (A4 portrait) : un bandeau « Groupe | Sexe » par famille d'épreuves, un bloc par
épreuve avec ses catégories, le meilleur résultat toutes catégories en surbrillance, la date en bleu pour les records de moins
d'un an, une étoile pour ce qui n'est pas (ou pas encore) dans SI-FFA. Pied de page : « ACL : date » et « page / total ».
Les PDF sont produits à partir des mêmes données que la page records.html (jeu de données `data`).
"""

import datetime
import os
import re

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas
from reportlab.platypus import BaseDocTemplate, Frame, KeepTogether, PageTemplate, Paragraph, Spacer, Table, TableStyle

VERT, BLEU, PALE = colors.HexColor("#007377"), colors.HexColor("#0a84ff"), colors.HexColor("#e0eaea")
SEXES = {0: ("Hommes", "Homme"), 1: ("Femmes", "Femme"), 2: ("Mixtes", "Mixte")}
FICHIERS = {0: "Records-ACL-Hommes.pdf", 1: "Records-ACL-Femmes.pdf", 2: "Records-ACL-Mixtes.pdf"}
_MASTERS = re.compile(r"^M\d")
_RELAIS = re.compile(r"^(4x|3x|5x|\d+x)", re.I)


def _mois(date):
    """'2019-06' -> '06/2019' ; année seule inchangée."""
    m = re.match(r"^(\d{4})-(\d{2})", date or "")
    return f"{m.group(2)}/{m.group(1)}" if m else (date or "")


def _recent(date, built):
    m = re.match(r"^(\d{4})-(\d{2})", date or "")
    if not m:
        return False
    d = datetime.date.fromisoformat(built)
    return (int(m.group(1)), int(m.group(2))) > (d.year - 1, d.month)


def _meilleurs(rows):
    """Meilleure valeur par épreuve, toutes catégories confondues (relais exclus, comme sur la page)."""
    best = {}
    for r in rows:
        if r[10] or r[12] is None:
            continue
        cur = best.get(r[1])
        if cur is None or (r[12] < cur if r[13] else r[12] > cur):
            best[r[1]] = r[12]
    return best


def groupes(data, sexe):
    """{groupe: {épreuve: [lignes]}} dans l'ordre du classeur ; masters exclus (le PDF historique s'arrête aux vétérans « VE »)."""
    out = {}
    for r in data["recall"]:
        if r[2] != sexe or _MASTERS.match(r[3] or ""):
            continue
        out.setdefault(r[0], {}).setdefault(r[1], []).append(r)
    return out


class _Numerote(canvas.Canvas):
    """Pied de page « ACL : date » et « n / N »."""

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self._pages = []
        self.pied = ""

    def showPage(self):
        self._pages.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        total = len(self._pages)
        for p in self._pages:
            self.__dict__.update(p)
            self.setFont("Helvetica", 7)
            self.setFillColor(colors.HexColor("#555555"))
            self.drawString(12 * mm, 8 * mm, self.pied)
            self.drawCentredString(A4[0] / 2, 8 * mm, f"{self._pageNumber} / {total}")
            super().showPage()
        super().save()


def ecrire_pdf(data, sexe, chemin):
    """Écrit le PDF des records d'un sexe ; renvoie le nombre de records, 0 (et aucun fichier) s'il n'y en a pas."""
    g = groupes(data, sexe)
    if not g:
        return 0
    built = data["built"]
    best = _meilleurs([r for evs in g.values() for rows in evs.values() for r in rows])
    titre = ParagraphStyle("t", fontName="Helvetica-Bold", fontSize=10, textColor=colors.white, alignment=1, leading=12)
    cel = ParagraphStyle("c", fontName="Helvetica", fontSize=7, leading=8.5)
    nom = ParagraphStyle("n", fontName="Helvetica-Bold", fontSize=7.5, leading=9)
    story, n = [], 0
    for groupe, evs in g.items():
        bandeau = Table([[Paragraph(f"{groupe} | {SEXES[sexe][1]}", titre)]], colWidths=[186 * mm])
        bandeau.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), VERT), ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 4)]))
        story += [bandeau, Spacer(1, 3 * mm)]
        for ev, rows in evs.items():
            lignes, style = [], [("FONT", (0, 0), (-1, -1), "Helvetica", 7), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("LINEBELOW", (1, 0), (-1, -1), 0.25, colors.HexColor("#cccccc")),
                                 ("TOPPADDING", (0, 0), (-1, -1), 1.2), ("BOTTOMPADDING", (0, 0), (-1, -1), 1.6), ("BOX", (0, 0), (-1, -1), 0.4, colors.HexColor("#888888"))]
            for i, r in enumerate(rows):
                n += 1
                etoile = " *" if (r[8] == "n" or r[15]) else ""
                lignes.append([Paragraph(ev, nom) if i == 0 else "", r[3], (r[4] or "") + etoile, Paragraph((r[5] or "").upper(), cel), _mois(r[6]), Paragraph(r[7] or "", cel)])
                top = r[12] is not None and not r[10] and best.get(ev) is not None and abs(r[12] - best[ev]) < 1e-9
                if top:
                    style += [("BACKGROUND", (1, i), (-1, i), VERT), ("TEXTCOLOR", (1, i), (-1, i), colors.white), ("FONT", (1, i), (-1, i), "Helvetica-Bold", 7)]
                    style.append(("BACKGROUND", (4, i), (4, i), VERT))
                if _recent(r[6], built):
                    style += [("BACKGROUND", (4, i), (4, i), BLEU), ("TEXTCOLOR", (4, i), (4, i), colors.white)]
            style.append(("SPAN", (0, 0), (0, len(rows) - 1)))
            t = Table(lignes, colWidths=[30 * mm, 9 * mm, 19 * mm, 70 * mm, 17 * mm, 41 * mm])
            t.setStyle(TableStyle(style))
            story += [KeepTogether([t]), Spacer(1, 2.2 * mm)]
    story.append(Paragraph("* : pas (encore) dans SI-FFA (record historique des PDF, ou résultat lu sur athle.fr en attente de confirmation). "
                           "Date en bleu : record de moins d'un an. Ligne colorée : meilleur résultat toutes catégories.", ParagraphStyle("p", fontName="Helvetica-Oblique", fontSize=6.5, textColor=colors.HexColor("#555555"))))
    os.makedirs(os.path.dirname(os.path.abspath(chemin)), exist_ok=True)
    doc = BaseDocTemplate(chemin, pagesize=A4, leftMargin=12 * mm, rightMargin=12 * mm, topMargin=12 * mm, bottomMargin=14 * mm,
                          title=f"Records du club – {SEXES[sexe][0]}", author="Athletic Club du Lyonnais")
    doc.addPageTemplates([PageTemplate(id="p", frames=[Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height, 0, 0, 0, 0)])])
    pied = f"ACL : {datetime.date.fromisoformat(built):%d/%m/%Y}"

    def fabrique(*a, **kw):
        c = _Numerote(*a, **kw)
        c.pied = pied
        return c

    doc.build(story, canvasmaker=fabrique)
    return n


def ecrire_tous(data, dossier):
    """Les trois PDF ; renvoie {nom de fichier: nombre de records} pour ceux qui existent."""
    return {FICHIERS[s]: k for s in SEXES if (k := ecrire_pdf(data, s, os.path.join(dossier, FICHIERS[s])))}
