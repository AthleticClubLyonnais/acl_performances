"""Couche GOLD : les records du club (uniquement), avec la provenance de chaque record.

Deux feuilles :
  « Records du classeur »  les records du classeur (individuels et relais), avec PROVENANCE
  « Records effectifs »    pour chaque épreuve / sexe / catégorie, le meilleur entre le classeur et les performances
                           valides (vent régulier) des données ; PROVENANCE = SIFFA, BASE ATHLE ou RECORD HISTORIQUE
Les performances (silver) restent toutes dans le silver.
"""

import datetime
import os

SEXES = ("H", "F", "Mixte")


def _date(d):
    return f"{d % 100:02d}/{d // 100 % 100:02d}/{d // 10000}"


def _provenance_classeur(r):
    return "RECORD HISTORIQUE" if r[8] == "n" and not r[10] else "BASE ATHLE" if r[15] else "SIFFA"


def construire(data):
    """Tables du gold à partir du jeu de données de la page."""
    clubs, ev = data["clubs"], data["events"]
    classeur = []
    for r in data["recall"]:
        classeur.append([r[0], r[1], SEXES[r[2]], r[3], r[4], r[5], r[9] or r[6], r[7], clubs[r[14]] if r[14] else "", _provenance_classeur(r)])
    # meilleur de chaque épreuve / sexe / catégorie dans les données (vent régulier uniquement)
    meilleur = {}
    for x in data["rows"]:
        if x[7]:       # vent illégal
            continue
        k = (x[0], x[1], x[2])
        bas = bool(ev[x[0]][3])
        if k not in meilleur or (x[3] < meilleur[k][3] if bas else x[3] > meilleur[k][3]):
            meilleur[k] = x
    effectifs = []
    for cle, (perf, nom, date, lieu, val, _exact) in ((k, v[:6]) for k, v in data["records"].items()):
        i, sx, cat = cle.split("|")
        i, sx = int(i), int(sx)
        bas = bool(ev[i][3])
        x = meilleur.get((i, sx, cat))
        code = (ev[i][0], SEXES[sx], cat)
        if x is not None and (x[3] < val if bas else x[3] > val):
            effectifs.append([*code, x[3], data["athletes"][x[5]], _date(x[4]), data["places"][x[6]], clubs[x[8]] if x[8] else "", "BASE ATHLE" if x[11] else "SIFFA", "données"])
        else:
            r = next((r for r in data["recall"] if r[1] == ev[i][0] and r[2] == sx and r[3] == cat and not r[10]), None)
            effectifs.append([*code, val, nom, date, lieu, clubs[r[14]] if r and r[14] else "", _provenance_classeur(r) if r else "SIFFA", "classeur"])
    return {"Records du classeur": (["Groupe", "Épreuve", "Sexe", "Catégorie", "Performance", "Athlète", "Date", "Lieu", "Club", "PROVENANCE"], classeur),
            "Records effectifs": (["Épreuve", "Sexe", "Catégorie", "Valeur", "Athlète", "Date", "Lieu", "Club", "PROVENANCE", "Origine du meilleur"], effectifs)}


def ecrire(tables, chemin):
    from openpyxl import Workbook
    from openpyxl.styles import Font

    wb = Workbook()
    wb.remove(wb.active)
    for nom, (entete, lignes) in tables.items():
        ws = wb.create_sheet(nom)
        ws.append(entete)
        for c in ws[1]:
            c.font = Font(bold=True)
        for r in lignes:
            ws.append(r)
        ws.freeze_panes = "A2"
        for col in ws.columns:
            ws.column_dimensions[col[0].column_letter].width = min(40, max(len(str(c.value or "")) for c in col[:200]) + 2)
    ws = wb.create_sheet("Informations")
    ws.append(["Généré le", datetime.date.today().isoformat()])
    ws.append(["Contenu", "Couche GOLD : records du club ; les performances sont dans le silver"])
    os.makedirs(os.path.dirname(os.path.abspath(chemin)), exist_ok=True)
    wb.save(chemin)
