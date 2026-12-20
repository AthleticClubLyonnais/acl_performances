"""Records Masters dérivés des données.

Le classeur des records (issu des PDF historiques) n'a souvent qu'un record « Vétérans » (`VE`, toutes tranches) ; seules quelques épreuves
(10 km route…) ont un record par tranche d'âge (`VEM0`…`VEM7` = Masters M0…M7). Or les données SI-FFA donnent l'année de naissance de chaque
athlète, donc la tranche de chaque performance (`M0`…`M7`, voir `athletics_performance.siffa_masters_bracket`).

`completer_masters` ajoute donc, pour chaque épreuve du classeur, le meilleur résultat valide (vent régulier) de chaque tranche qui n'a pas
de record dans le classeur, puis aligne le record « Masters » (`VE`, toutes tranches) sur le meilleur record de tranche : il ne peut pas être
moins bon que celui d'une tranche. Les enregistrements du classeur ne sont jamais modifiés (copies) ; ces records sont recalculés à chaque
construction à partir des données, ils ne sont pas stockés dans la mémoire des records.
"""

import dataclasses
import re


_MASTER = re.compile(r"^M\d$")
SEXES = ("M", "F")


def _mieux(a, b, bas):
    return a < b - 1e-9 if bas else a > b + 1e-9


def _decrire(modele, categorie, x, texte, noms, lieux, verification):
    d = x[4]
    return dataclasses.replace(
        modele, category=categorie, exists=True, performance=texte, value=x[3], value_comp=None, athlete=noms[x[5]],
        date_record=f"{d // 10000}-{d // 100 % 100:02d}", place=lieux[x[6]],
        exact_date=f"{d % 100:02d}/{d // 100 % 100:02d}/{d // 10000}", verification=verification, key="", year=str(d // 10000),
        perf_note="", source_pdf="", comment="")


def completer_masters(recs, rows, textes, evs, aths, places, mn):
    """Renvoie (records complétés, nombre de records de tranche ajoutés, nombre de records « Masters » relevés).

    recs : records du classeur (ClubRecord) ; rows/textes : lignes du jeu de données de la page et leur résultat écrit ;
    evs : {épreuve: indice} ; aths : {clé: [indice, nom]} ; places : {lieu: indice} ; mn : {épreuve: True si le plus petit est le meilleur}.
    """
    evn = {i: n for n, i in evs.items()}
    noms = {i: nm for i, nm in aths.values()}
    lieux = {i: p for p, i in places.items()}
    modele = {}
    for r in recs:
        if r.is_individual and r.sex in SEXES:
            modele.setdefault((r.event, r.sex), r)
    existants = {(r.event, r.sex, r.category.replace("VEM", "M") if r.category.startswith("VEM") else r.category): i
                 for i, r in enumerate(recs) if r.exists and r.is_individual and r.sex in SEXES}
    meilleur = {}
    for i in sorted(range(len(rows)), key=lambda i: rows[i][4]):
        x = rows[i]
        if x[7] or not _MASTER.match(x[2]) or x[1] not in (0, 1):      # vent irrégulier, pas une tranche de Masters, mixte
            continue
        e = evn[x[0]]
        if (e, SEXES[x[1]]) not in modele:
            continue
        k = (e, SEXES[x[1]], x[2])
        if k in existants:
            continue
        if k not in meilleur or _mieux(x[3], rows[meilleur[k]][3], bool(mn.get(e, True))):
            meilleur[k] = i
    sortie = list(recs)
    ajoutes = []
    for (e, sx, cat), i in meilleur.items():
        x = rows[i]
        ajoutes.append(_decrire(modele[(e, sx)], cat, x, textes[i], noms, lieux, "NON RETROUVE" if x[11] else "RETROUVE SIFFA"))
    sortie += ajoutes
    # record « Masters » (VE) : au moins aussi bon que le meilleur record de tranche
    releves = 0
    tranches = {}
    for r in sortie:
        if r.exists and r.is_individual and r.sex in SEXES and r.value_effective not in (None, ""):
            c = r.category.replace("VEM", "M") if r.category.startswith("VEM") else r.category
            if _MASTER.match(c):
                bas = bool(mn.get(r.event, r.better_is != "max"))
                k = (r.event, r.sex)
                if k not in tranches or _mieux(float(r.value_effective), float(tranches[k].value_effective), bas):
                    tranches[k] = r
    for (e, sx), t in tranches.items():
        bas = bool(mn.get(e, True))
        ve = next((j for j, r in enumerate(sortie) if r.event == e and r.sex == sx and r.category == "VE" and r.is_individual), None)
        if ve is not None and sortie[ve].exists and sortie[ve].value_effective not in (None, "") and not _mieux(float(t.value_effective), float(sortie[ve].value_effective), bas):
            continue
        n = dataclasses.replace(t, category="VE", key="")
        if ve is None:
            sortie.append(n)
        else:
            sortie[ve] = n
        releves += 1
    return sortie, len(ajoutes), releves
