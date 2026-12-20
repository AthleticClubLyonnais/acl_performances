"""Couche SILVER : toutes les performances, nettoyées, sans doublons, avec provenance.

Entrée : lignes SI-FFA (bronze SI-FFA) et lignes athle.fr (bronze base athle), au format du package (78 valeurs :
76 colonnes SI-FFA + fichier source + club d'origine).
Sortie : même disposition, où la valeur « source » est remplacée par la PROVENANCE :
  SIFFA               export officiel
  BASE ATHLE          lu sur athle.fr, absent de SI-FFA (pas encore confirmé)
  RECORD HISTORIQUE   record du classeur sans performance retrouvée dans SI-FFA ni athle.fr (ajouté après le calcul des records)
Le club d'origine (colonne LICENCE : ACL, ACT, ACD, ACM) est attribué ici, et non plus à l'extraction SI-FFA.

Fichier : out/silver/SILVER_performances.csv (`;`, UTF-8) = 76 colonnes SI-FFA + LICENCE + PROVENANCE.
"""

import collections
import csv
import os
import re

from athletics_performance.siffa import SIFFA_COLUMNS, SIFFA_NCOL
from fusion_base_athle import _name_key, _plain, merge_with_siffa

SIFFA, BASE, HISTORIQUE = "SIFFA", "BASE ATHLE", "RECORD HISTORIQUE"
COLONNES = list(SIFFA_COLUMNS) + ["LICENCE", "PROVENANCE"]
_I = {n: i for i, n in enumerate(SIFFA_COLUMNS)}
SRC, ORIGINE = SIFFA_NCOL, SIFFA_NCOL + 1
_ECOLE = re.compile(r"^\s*(col|coll|lyc|lycee|ecole)\b", re.I)


def saison(date):
    """Saison SI-FFA = année de fin ; elle change au 1er septembre."""
    try:
        j, m, a = date.split("/")
        return int(a) + (1 if int(m) >= 9 else 0)
    except ValueError:
        return 0


def attribuer_clubs(rows):
    """Club d'origine des lignes qui n'en ont pas, selon les règles du club (dans cet ordre) :
    1. libellé du club puis 2. numéro de club d'une section (déjà appliqués à la lecture, cf. acl_settings.ACL_SECTIONS),
    3. autres performances du même athlète (même licence, même saison) si elles désignent un seul club,
    4. relais : relayeurs retrouvés par leur nom dans la même saison, s'ils désignent un seul club,
    5. à défaut : ACT avant la saison 2019-2020, ACL ensuite.
    Un établissement scolaire (« Col Tassin… ») n'est jamais pris pour la section du même nom.
    Renvoie le nombre de lignes pour chaque règle."""
    n = collections.Counter()
    for r in rows:
        if r[ORIGINE] == "ACT" and _ECOLE.match(r[_I["CLUB"]]) and r[_I["NO_CLUB"]].strip().zfill(6) != "069069":
            r[ORIGINE] = ""
    par_lic = collections.defaultdict(set)      # (licence, saison) -> clubs
    par_nom = collections.defaultdict(lambda: collections.defaultdict(set))   # saison -> nom -> clubs
    for r in rows:
        if r[ORIGINE]:
            s = saison(r[_I["DATE_COMPET"]])
            if r[_I["NO_LICENCE"]].strip():
                par_lic[(r[_I["NO_LICENCE"]].strip(), s)].add(r[ORIGINE])
            if not r[_I["DETAIL_RELAIS"]].strip():
                par_nom[s][_name_key(r[_I["NOM"]], r[_I["PRENOM"]])].add(r[ORIGINE])
    for r in rows:
        if r[ORIGINE]:
            n["libellé ou numéro de club"] += 1
            continue
        s = saison(r[_I["DATE_COMPET"]])
        clubs = par_lic.get((r[_I["NO_LICENCE"]].strip(), s), set()) if r[_I["NO_LICENCE"]].strip() else set()
        if len(clubs) == 1:
            r[ORIGINE] = next(iter(clubs)); n["autres performances de l'athlète"] += 1
            continue
        detail = r[_I["DETAIL_RELAIS"]].strip()
        if detail:
            mots = set(re.findall(r"\w+", _plain(detail)))
            trouves = {next(iter(c)) for nom, c in par_nom[s].items() if len(c) == 1 and set(nom.split()) <= mots}
            if len(trouves) == 1:
                r[ORIGINE] = next(iter(trouves)); n["relayeurs"] += 1
                continue
        r[ORIGINE] = "ACT" if s < 2020 else "ACL"
        n["par défaut"] += 1
    return n


def dedoublonner(rows):
    """Une seule ligne par performance (un athlète présent dans les exports ACL et ACT) ; la première est gardée."""
    vus, garde = set(), []
    for r in rows:
        k = (r[1], r[0], r[12], r[37], r[31], r[32], r[19], r[18], r[16], r[15], r[13][:20])
        if k in vus:
            continue
        vus.add(k)
        garde.append(r)
    return garde


def construire(siffa_rows, base_rows, diag, rapport=None):
    """SI-FFA d'abord, puis les lignes athle.fr absentes de SI-FFA. Renvoie (lignes silver, statistiques de fusion)."""
    siffa = dedoublonner([list(r) for r in siffa_rows])
    for r in siffa:
        r[SRC] = SIFFA
    base = [list(r) for r in base_rows]
    for r in base:
        r[SRC] = BASE
    rows, stats = merge_with_siffa(siffa, base, diag, rapport)
    regles = attribuer_clubs(rows)
    diag.info("     club d'origine : " + ", ".join(f"{v} {k}" for k, v in regles.items()))
    return rows, stats


def lignes_historiques(recall, etiquettes):
    """Lignes « RECORD HISTORIQUE » : records individuels du classeur retrouvés ni dans SI-FFA ni sur athle.fr."""
    out = []
    for r in recall:
        if r[10] or r[8] != "n":      # relais, ou record retrouvé
            continue
        row = [""] * (SIFFA_NCOL + 2)
        row[_I["DATE_COMPET"]] = r[9] or r[6]
        row[_I["NOM_EPREUVE"]] = r[1]
        row[_I["PERF_FORMATEE"]] = r[4]
        row[_I["NOM"]] = r[5]
        row[_I["SEXE_ATHLETE"]] = {0: "M", 1: "F"}.get(r[2], "")
        row[_I["CATEG_ATHLETE"]] = r[3]
        row[_I["VILLE_COMPET"]] = r[7]
        row[SRC], row[ORIGINE] = HISTORIQUE, etiquettes[r[14]] if r[14] else ""
        out.append(row)
    return out


def ecrire(rows, chemin):
    os.makedirs(os.path.dirname(os.path.abspath(chemin)), exist_ok=True)
    with open(chemin, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, delimiter=";", lineterminator="\n")
        w.writerow(COLONNES)
        for r in rows:
            w.writerow(r[:SIFFA_NCOL] + [r[ORIGINE], r[SRC]])


def lire(chemin):
    """Relit le silver : lignes à 78 valeurs (source = PROVENANCE, origine = LICENCE)."""
    rows = []
    with open(chemin, encoding="utf-8", newline="") as f:
        rd = csv.reader(f, delimiter=";")
        h = {n: i for i, n in enumerate(next(rd))}
        pick = [h.get(n) for n in SIFFA_COLUMNS]
        for r in rd:
            row = [r[j] if j is not None and j < len(r) else "" for j in pick]
            row.append(r[h["PROVENANCE"]] if "PROVENANCE" in h else SIFFA)
            row.append(r[h["LICENCE"]].strip().upper() if "LICENCE" in h else "")
            rows.append(row)
    return rows


def resume(rows):
    return collections.Counter(r[SRC] for r in rows)

