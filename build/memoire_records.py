"""Mémoire des records : `GOLD_records_club_ACL.csv`, le classeur des records tenu à jour par le pipeline.

Au premier lancement, la base est le classeur du Drive (RECORDS_GESTION_AUTOMATIQUE) ; ensuite, la base est ce CSV, déposé dans
APP_ACL_PERFORMANCES. Il a les colonnes de la feuille « Records » du classeur (`;`, UTF-8). Après chaque construction :
  - un record battu par une performance des données prend la valeur, l'athlète, la date et le lieu de cette performance ;
  - `verification` vaut « RETROUVE SIFFA » si le record est dans SI-FFA, « NON RETROUVE » s'il n'y est pas (ou pas encore) : c'est
    ce qui produit l'étoile et la provenance « RECORD HISTORIQUE » / « BASE ATHLE ».
Le fichier ne contient aucune date de génération : sans changement des données il est identique d'une exécution à l'autre.
"""

import csv
import datetime
import os

FEUILLE = "Records"
ENTIERS = ("record_existe", "relais", "mixte", "annee")
REELS = ("perf_num", "perf_num_comp")
TROUVE, ABSENT = "RETROUVE SIFFA", "NON RETROUVE"


def _texte(v):
    if v is None:
        return ""
    if isinstance(v, datetime.datetime):
        v = v.date()
    if isinstance(v, datetime.date):
        return v.strftime("%d/%m/%Y")
    if isinstance(v, float) and v == int(v) and abs(v) > 1900:     # année lue en flottant
        return str(int(v))
    return str(v)


def completer_colonnes(chemin):
    """Ajoute (vides) les colonnes exigées par le lecteur du package et absentes d'un classeur plus ancien ; renvoie celles ajoutées.

    Travaille sur la copie locale du classeur ; les autres feuilles (Verification…) sont conservées.
    """
    from athletics_performance.club_records import RECORDS_REQUIRED_COLUMNS
    from openpyxl import load_workbook

    wb = load_workbook(chemin)
    ws = wb[FEUILLE]
    entete = [c.value for c in ws[1]]
    ajout = [c for c in RECORDS_REQUIRED_COLUMNS if c not in entete]
    for c in ajout:
        ws.cell(row=1, column=ws.max_column + 1, value=c)
    if ajout:
        wb.save(chemin)
    return ajout


def lire_classeur(chemin):
    """(en-tête, lignes en dict) de la feuille Records ; les cellules vides sont None."""
    from openpyxl import load_workbook

    ws = load_workbook(chemin, read_only=True, data_only=True)[FEUILLE]
    it = ws.iter_rows(values_only=True)
    entete = [str(c) for c in next(it) if c is not None]
    lignes = [dict(zip(entete, r)) for r in it if any(c not in (None, "") for c in r[: len(entete)])]
    return entete, lignes


def ecrire_csv(entete, lignes, chemin):
    os.makedirs(os.path.dirname(os.path.abspath(chemin)), exist_ok=True)
    with open(chemin, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, delimiter=";", lineterminator="\n")
        w.writerow(entete)
        for r in lignes:
            w.writerow([_texte(r.get(c)) for c in entete])


def csv_vers_classeur(chemin_csv, chemin_xlsx):
    """Recrée un classeur (feuille Records) à partir du CSV, avec les types attendus par le lecteur du package."""
    from openpyxl import Workbook

    with open(chemin_csv, encoding="utf-8", newline="") as f:
        lecteur = csv.reader(f, delimiter=";")
        entete = next(lecteur)
        wb = Workbook()
        ws = wb.active
        ws.title = FEUILLE
        ws.append(entete)
        for ligne in lecteur:
            vals = []
            for c, v in zip(entete, ligne):
                if v == "":
                    vals.append(None)
                elif c in ENTIERS:
                    vals.append(int(float(v)))
                elif c in REELS:
                    vals.append(float(v))
                else:
                    vals.append(v)
            ws.append(vals)
    os.makedirs(os.path.dirname(os.path.abspath(chemin_xlsx)), exist_ok=True)
    wb.save(chemin_xlsx)


def _indexer(data, tk):
    """Meilleure performance par (épreuve, sexe, catégorie) et résultats présents dans les données (0 = SI-FFA, 1 = athle.fr seul)."""
    ev = data["events"]
    noms = data["athletes"]
    meilleur, trouve = {}, {}
    for i, x in enumerate(data["rows"]):
        if x[7]:        # vent illégal
            continue
        bas = bool(ev[x[0]][3])
        k = (ev[x[0]][0], x[1], x[2])
        if k not in meilleur or (x[3] < data["rows"][meilleur[k]][3] if bas else x[3] > data["rows"][meilleur[k]][3]):
            meilleur[k] = i
        kt = (ev[x[0]][0], x[1], round(x[3], 2), tk(noms[x[5]]))
        trouve[kt] = min(trouve.get(kt, 1), x[11])
    return meilleur, trouve


def _derniere_siffa(data):
    """Dernière date (AAAAMMJJ) des performances lues dans SI-FFA (hors lignes athle.fr seul)."""
    return max((x[4] for x in data["rows"] if not x[11]), default=0)


def _posterieur(rc, derniere):
    """Le record (ligne `recall`) est-il daté après la dernière date SI-FFA, donc impossible à y trouver encore ?"""
    if not derniere:
        return False
    exacte = str(rc[9] or "")
    if len(exacte) == 10 and exacte[2] == "/" and exacte[5] == "/":
        return int(exacte[6:] + exacte[3:5] + exacte[:2]) > derniere
    d = str(rc[6] or "")
    if len(d) >= 7 and d[:4].isdigit() and d[5:7].isdigit():
        return int(d[:4]) * 100 + int(d[5:7]) >= derniere // 100
    return d[:4].isdigit() and int(d[:4]) > derniere // 10000


def verifier_en_direct(data, recs, tk):
    """Recalcule `verification` des records individuels avec les données du jour, sur les objets `recs` ; renvoie le nombre modifiés.

    Sans cela, la colonne du classeur (écrite lors d'une ancienne comparaison) reste telle quelle : un record désormais présent
    dans SI-FFA garderait son étoile. Un record absent des données garde sa valeur (il reste « historique »).
    """
    _, trouve = _indexer(data, tk)
    derniere = _derniere_siffa(data)
    n = 0
    for d, rc in zip(recs, data["recall"]):
        v = d.value_effective
        if rc[10] or v in (None, "") or rc[2] not in (0, 1):
            continue
        p = trouve.get((d.event, rc[2], round(float(v), 2), tk(rc[5])))
        if p is None:
            if not _posterieur(rc, derniere):
                continue
            nouveau = ABSENT          # sans correspondance et postérieur au dernier export SI-FFA : pas (encore) dans SI-FFA
        else:
            nouveau = ABSENT if p else TROUVE
        if d.verification != nouveau:
            d.verification = nouveau
            n += 1
    return n


def mettre_a_jour(chemin_classeur, data, recs, textes, tk, chemin_csv):
    """Écrit le CSV : le classeur de départ, mis à jour avec les performances des données.

    `recs` : les records existants (ClubRecord), dans l'ordre de `data['recall']` ; `textes` : résultat écrit de chaque ligne
    de `data['rows']` ; `tk` : clé de comparaison des noms d'athlètes.
    """
    entete, lignes = lire_classeur(chemin_classeur)
    brut = {str(r.get("cle")): r for r in lignes if r.get("cle") not in (None, "")}
    ev = data["events"]
    noms, lieux = data["athletes"], data["places"]
    meilleur, trouve = _indexer(data, tk)
    derniere = _derniere_siffa(data)
    sexes = ("M", "F")
    for d, rc in zip(recs, data["recall"]):
        r = brut.get(str(d.key))
        if r is None:
            continue
        r["epreuve"] = d.event      # écriture unifiée (le classeur peut mêler « Heure Piste » et « Heure piste »)
        if rc[10]:       # relais : n'est mis à jour que s'il a été battu par un relais des données
            if rc[8] == "d":
                r.update(performance=rc[4], perf_num=rc[12], perf_num_comp=None, athlete=rc[5], date_record=rc[6], lieu=rc[7], date_exacte=rc[9] or None, verification=TROUVE)
                r["annee"] = int(str(rc[6])[:4]) if str(rc[6])[:4].isdigit() else r.get("annee")
            continue
        v = d.value_effective
        if v in (None, "") or d.sex not in sexes:
            continue
        v = float(v)
        cat = "M" + d.category[3:] if d.category.startswith("VEM") else d.category
        i = meilleur.get((d.event, rc[2], cat))
        if i is not None:
            x = data["rows"][i]
            if (x[3] < v - 1e-9) if bool(ev[x[0]][3]) else (x[3] > v + 1e-9):
                di = x[4]
                r.update(performance=textes[i], perf_num=x[3], perf_num_comp=None, athlete=noms[x[5]], date_record=f"{di // 10000}-{di // 100 % 100:02d}",
                         annee=di // 10000, lieu=lieux[x[6]], date_exacte=f"{di % 100:02d}/{di // 100 % 100:02d}/{di // 10000}",
                         verification=ABSENT if x[11] else TROUVE)
                continue
        p = trouve.get((d.event, rc[2], round(v, 2), tk(rc[5])))
        if p is not None:
            r["verification"] = ABSENT if p else TROUVE
        elif _posterieur(rc, derniere):
            r["verification"] = ABSENT
    ecrire_csv(entete, lignes, chemin_csv)
    return len(lignes)
