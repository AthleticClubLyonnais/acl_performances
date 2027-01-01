"""Records Masters dérivés des données.

Au club, les M0 (35-39 ans) comptent avec les seniors (`acl_settings.CATEGORIES_REGROUPEES`) : leurs performances arrivent ici déjà en `SE`,
et `regrouper_m0` fait de même pour les records du classeur. Les tranches Masters vont donc de M1 (40 ans) à M7.

Le classeur des records (issu des PDF historiques) n'a souvent qu'un record « Vétérans » (`VE`, toutes tranches) ; seules quelques épreuves
(10 km route…) ont un record par tranche d'âge (`VEM1`…`VEM7` = Masters M1…M7). Or les données SI-FFA donnent l'année de naissance de chaque
athlète, donc la tranche de chaque performance (`M1`…`M7`, voir `athletics_performance.siffa_masters_bracket`).

`completer_masters` ajoute donc, pour chaque épreuve du classeur, le meilleur résultat valide (vent régulier) de chaque tranche qui n'a pas
de record dans le classeur, puis aligne le record « Masters » (`VE`, toutes tranches) sur le meilleur record de tranche : il ne peut pas être
moins bon que celui d'une tranche. Les enregistrements du classeur ne sont jamais modifiés (copies) ; ces records sont recalculés à chaque
construction à partir des données, ils ne sont pas stockés dans la mémoire des records.
"""

import dataclasses
import datetime
import re

from athletics_performance.rules import masters_bracket

_MASTER = re.compile(r"^M\d$")
SEXES = ("M", "F")


def _mieux(a, b, bas):
    return a < b - 1e-9 if bas else a > b + 1e-9


def _est_m0(r, naissance):
    """Le record a-t-il été établi entre 35 et 39 ans ? False si l'année de naissance ou la date est inconnue (ou si l'année seule ne tranche pas)."""
    d = str(r.date_record or "")
    if not naissance or not re.match(r"^\d{4}", d):
        return False
    an = int(d[:4])
    mois = (int(d[5:7]),) if re.match(r"^\d{4}-\d{2}", d) else (1, 12)
    return all(masters_bracket(naissance, datetime.date(an, m, 15)) == 0 for m in mois)


def regrouper_m0(recs, naissance_de, mn):
    """Records du classeur, M0 regroupés avec les seniors ; renvoie (records, nombre de records seniors relevés, nombre de « Masters » écartés).

    - un record `VEM0` disparaît ; s'il est meilleur que le record `SE`, il le remplace (en gardant sa clé, pour la mémoire des records) ;
    - un record « Masters » (`VE`) établi par un M0 n'est plus un record Masters : même traitement, et `completer_masters` recrée ensuite le
      record Masters à partir des tranches M1 et plus. Si l'âge est inconnu, le record est conservé.

    naissance_de : fonction nom d'athlète → année de naissance (ou None) ; mn : {épreuve: True si le plus petit est le meilleur}.
    """
    sortie, candidats, ecartes = [], [], 0
    for r in recs:
        if r.exists and r.is_individual and r.sex in SEXES:
            if r.category == "VEM0":
                candidats.append(r)
                continue
            if r.category == "VE" and _est_m0(r, naissance_de(r.athlete)):
                candidats.append(r)
                ecartes += 1
                continue
        elif r.category == "VEM0":
            continue
        sortie.append(r)
    releves = set()
    for c in candidats:
        if c.value_effective in (None, ""):
            continue
        bas = bool(mn.get(c.event, c.better_is != "max"))
        j = next((i for i, r in enumerate(sortie) if r.event == c.event and r.sex == c.sex and r.category == "SE" and r.is_individual), None)
        if j is None:
            sortie.append(dataclasses.replace(c, category="SE", key=""))
        elif not sortie[j].exists or sortie[j].value_effective in (None, "") or _mieux(float(c.value_effective), float(sortie[j].value_effective), bas):
            sortie[j] = dataclasses.replace(c, category="SE", key=sortie[j].key)
        else:
            continue
        releves.add((c.event, c.sex))
    return sortie, len(releves), ecartes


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
