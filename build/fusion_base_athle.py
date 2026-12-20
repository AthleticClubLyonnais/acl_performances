"""Fusion des résultats de la base athle.fr avec les exports SI-FFA (SI-FFA prioritaire).

Les lignes de la base qui restent après fusion portent un nom de fichier source commençant par
``SOURCE_BASE_ATHLE`` : la page les marque « en attente de confirmation par SI-FFA » (▲).
Cette logique est propre à l'application : la bibliothèque `athletics-performance` ne fait que lire la base.
"""

import collections
import datetime
import re
import unicodedata
from collections.abc import Sequence
from dataclasses import dataclass

from athletics_performance import Diagnostics
from athletics_performance.siffa import SIFFA_COLUMNS, SIFFA_NCOL, parse_siffa_value

SOURCE_BASE_ATHLE = "base_athle_"  # préfixe des fichiers écrits par fetch_base_athle.py

_IDX = {name: i for i, name in enumerate(SIFFA_COLUMNS)}


@dataclass
class MergeStats:
    """What `merge_with_siffa` did.

    Attributes
    ----------
    siffa_rows, base_rows : int
        Sizes of the two inputs.
    base_internal_duplicates : int
        Same result listed twice by the base (e.g. under two clubs).
    base_duplicates_of_siffa : int
        Base lines already in SI-FFA: dropped.
    base_added : int
        Base lines kept.
    siffa_last : datetime.date or None
        Most recent SI-FFA date.
    added_before_siffa_end : int
        Kept base lines dated within the SI-FFA period (to check).
    licences_filled : int
        Kept base lines given the licence of the SI-FFA athlete of the same name.
    licences_unknown : int
        Kept base lines whose athlete is unknown to SI-FFA, or ambiguous.
    """

    siffa_rows: int = 0
    base_rows: int = 0
    base_internal_duplicates: int = 0
    base_duplicates_of_siffa: int = 0
    base_added: int = 0
    siffa_last: datetime.date | None = None
    added_before_siffa_end: int = 0
    licences_filled: int = 0
    licences_unknown: int = 0


_PAYS = re.compile(r"\s*\(([A-Za-z]{3})\)\s*$")


def _sans_pays(row: list[str]) -> None:
    """« Carol-Ann (GER) » : le pays d'origine que la base ajoute au prénom ou au nom passe dans NATIONALITE."""
    for col in ("PRENOM", "NOM"):
        m = _PAYS.search(row[_I[col]])
        if m:
            row[_I[col]] = _PAYS.sub("", row[_I[col]])
            if not row[_I["NATIONALITE"]].strip():
                row[_I["NATIONALITE"]] = m.group(1).upper()


def _plain(text: str) -> str:
    """Lower-case, accent-free, hyphens as spaces."""
    t = unicodedata.normalize("NFD", text.lower().replace("-", " ").replace("'", " "))
    return " ".join("".join(c for c in t if not unicodedata.combining(c)).split())


def _name_key(last: str, first: str) -> str:
    """Name written ``LAST First`` or ``First LAST``: same key (words sorted)."""
    return " ".join(sorted(_plain(f"{last} {first}").split()))


_I = _IDX  # short alias


def _row_key(row: Sequence[str]) -> tuple[str, str, str]:
    """``(date, athlete, event)`` of a SI-FFA-like row; relays share ``"#relay"``."""
    name = "#relay" if row[_I["DETAIL_RELAIS"]].strip() else _name_key(row[_I["NOM"]], row[_I["PRENOM"]])
    event = _plain(row[_I["NOM_EPREUVE"]].split(" / ")[0])
    return row[_I["DATE_COMPET"]].strip(), name, event.replace(" ", "")


def _values(row: Sequence[str]) -> set[float]:
    out = set()
    for col in ("PERF_FORMATEE", "PERF_RELLE_FORMATEE"):
        v, _ = parse_siffa_value(row[_I[col]])
        if v is not None:
            out.add(round(v, 2))
    return out


def _same_event(a: str, b: str) -> bool:
    """Event keys are equal, or one is the 24-character truncation of the other."""
    return a == b or (len(a) >= 20 and b.startswith(a)) or (len(b) >= 20 and a.startswith(b))


def _parse_date(text: str) -> datetime.date | None:
    try:
        d, m, y = text.split("/")
        return datetime.date(int(y), int(m), int(d))
    except ValueError:
        return None


def _fill_licences(kept: list[list[str]], siffa_rows: Sequence[Sequence[str]], stats: MergeStats, statuts: dict | None = None) -> None:
    """Give the base lines the licence of the SI-FFA athlete with the same name.

    The base shows no licence, so without this an athlete would appear twice
    (once with the licence, once under the name alone).  When several licences
    share a name, the birth year decides; if it does not, the line is left alone.
    """
    known: dict[str, set[tuple[str, str]]] = collections.defaultdict(set)
    for r in siffa_rows:
        lic = r[_I["NO_LICENCE"]].strip()
        if lic and not r[_I["DETAIL_RELAIS"]].strip():
            known[_name_key(r[_I["NOM"]], r[_I["PRENOM"]])].add((lic, r[_I["ANNEE_NAISSANCE"]].strip()))
    for r in kept:
        if r[_I["NO_LICENCE"]].strip() or r[_I["DETAIL_RELAIS"]].strip():
            continue
        cands = known.get(_name_key(r[_I["NOM"]], r[_I["PRENOM"]]), set())
        year = r[_I["ANNEE_NAISSANCE"]].strip()
        if year and len({lic for lic, _ in cands}) > 1:
            cands = {c for c in cands if c[1] == year}
        licences = {lic for lic, _ in cands}
        if len(licences) == 1:
            r[_I["NO_LICENCE"]] = next(iter(licences))
            stats.licences_filled += 1
            if statuts is not None:
                statuts[id(r)] = "RETROUVEE"
        else:
            stats.licences_unknown += 1
            if statuts is not None:
                statuts[id(r)] = "HOMONYMES" if licences else "ATHLETE_INCONNU_DE_SIFFA"


def merge_with_siffa(
    siffa_rows: Sequence[list[str]],
    base_rows: Sequence[list[str]],
    diagnostics: Diagnostics | None = None,
    rapport: list | None = None,
) -> tuple[list[list[str]], MergeStats]:
    """Add the lines of the athle.fr base that SI-FFA does not have (SI-FFA first).

    A base line is a duplicate of a SI-FFA line when they share the **date**, the
    **athlete** (name words in any order, accents ignored; relays together) and the
    **event** (the base truncates long names at 24 characters).  Within these,
    lines with the same result (official or real time) are paired first, then
    the remaining ones one by one: an athlete who ran twice the same day keeps
    both lines, and a result written differently by the two sources
    (hand timing, rounding) is still recognised.

    Parameters
    ----------
    siffa_rows : list of list of str
        Rows from `read_siffa_exports` (kept untouched, in order).
    base_rows : list of list of str
        Rows from `to_siffa_rows` or read back from a CSV written by
        `write_siffa_csv`.
    rapport : list, optional
        Receives one dict per base line: what became of it (duplicate, already in SI-FFA, added) and why.
    diagnostics : Diagnostics, optional
        Receives an information line and, when lines dated within the SI-FFA
        period are kept, a warning (they may be results missing from SI-FFA, or
        a naming difference worth checking).

    Returns
    -------
    rows, stats
        SI-FFA rows followed by the kept base rows (oldest first), and a
        `MergeStats`.

    Examples
    --------
    >>> def row(date, last, first, event, perf):
    ...     r = [""] * (SIFFA_NCOL + 2)
    ...     r[1], r[13], r[19], r[31], r[32] = date, event, perf, last, first
    ...     return r
    >>> siffa = [row("13/12/2026", "BRUNET", "Julien", "60m - Salle / TCM", "7''02")]
    >>> base = [row("13/12/2026", "BRUNET", "Julien", "60m - Salle / TCM", "7''02"),
    ...         row("19/12/2026", "BRUNET", "Julien", "5 Km Route / Elite M", "14'12''")]
    >>> rows, stats = merge_with_siffa(siffa, base)
    >>> len(rows), stats.base_duplicates_of_siffa, stats.base_added
    (2, 1, 1)
    """
    diag = diagnostics or Diagnostics(echo=False)
    stats = MergeStats(siffa_rows=len(siffa_rows), base_rows=len(base_rows))
    dates = [d for d in (_parse_date(r[_I["DATE_COMPET"]]) for r in siffa_rows) if d]
    stats.siffa_last = max(dates) if dates else None

    # the same result listed under two clubs of the base is kept once
    seen: set[tuple] = set()
    base: list[list[str]] = []
    trace: list[dict] = []
    skip = {
        _I["NO_CLUB"],
        _I["CLUB"],
        _I["DEPT_ATHLETE"],
        _I["LIGUE_ATHLETE"],
        SIFFA_NCOL,
        SIFFA_NCOL + 1,
    }
    for r in base_rows:
        _sans_pays(r)
        k = tuple(v for i, v in enumerate(r) if i not in skip)
        if k in seen:
            stats.base_internal_duplicates += 1
            trace.append({"statut": "DOUBLON_INTERNE", "row": r})
            continue
        seen.add(k)
        base.append(r)

    # athle.fr liste parfois une performance en salle sous deux épreuves (« Triple saut » et « Triple saut - Salle ») : on ne garde que la salle
    def _sans_salle(r):
        ev = _plain(r[_I["NOM_EPREUVE"]].split(" / ")[0])
        return re.sub(r"[-\s]*salle\b", "", ev).replace(" ", ""), "salle" in ev

    salle = {(r[_I["DATE_COMPET"]].strip(), _name_key(r[_I["NOM"]], r[_I["PRENOM"]]), r[_I["PERF_FORMATEE"]].strip(), _sans_salle(r)[0])
             for r in base if _sans_salle(r)[1] and not r[_I["DETAIL_RELAIS"]].strip()}
    gardees = []
    for r in base:
        cle = (r[_I["DATE_COMPET"]].strip(), _name_key(r[_I["NOM"]], r[_I["PRENOM"]]), r[_I["PERF_FORMATEE"]].strip(), _sans_salle(r)[0])
        if not _sans_salle(r)[1] and not r[_I["DETAIL_RELAIS"]].strip() and cle in salle:
            stats.base_internal_duplicates += 1
            trace.append({"statut": "DOUBLON_INTERNE", "row": r, "remarque": "même résultat listé aussi en salle : seule l'épreuve « Salle » est conservée"})
            continue
        gardees.append(r)
    base = gardees

    by_key: dict[tuple[str, str], list[tuple[str, list[str]]]] = collections.defaultdict(list)
    tout: dict[tuple[str, str], list[list[str]]] = collections.defaultdict(list)
    par_jour: collections.Counter = collections.Counter()
    for r in siffa_rows:
        date, name, event = _row_key(r)
        by_key[(date, name)].append((event, r))
        tout[(date, name)].append(r)
        par_jour[date] += 1

    kept: list[list[str]] = []
    for r in base:
        date, name, event = _row_key(r)
        pool = by_key.get((date, name), [])
        match = next(
            (i for i, (ev, sr) in enumerate(pool) if _same_event(event, ev) and _values(r) & _values(sr)),
            None,
        )
        if match is None:  # same event but a different writing of the result
            match = next((i for i, (ev, _) in enumerate(pool) if _same_event(event, ev)), None)
        if match is not None:
            ev_s, sr = pool.pop(match)  # a SI-FFA line answers one base line only
            stats.base_duplicates_of_siffa += 1
            memes = bool(_values(r) & _values(sr))
            trace.append({"statut": "DEJA_DANS_SIFFA", "row": r, "siffa": sr,
                          "remarque": "résultat identique" if memes else "même épreuve, résultat écrit autrement (à comparer)"})
        else:
            kept.append(r)
            trace.append({"statut": "AJOUTEE", "row": r, "date": date, "name": name})
    statuts: dict = {}
    _fill_licences(kept, siffa_rows, stats, statuts)
    kept.sort(key=lambda r: _parse_date(r[_I["DATE_COMPET"]]) or datetime.date.min)
    stats.base_added = len(kept)
    if stats.siffa_last:
        stats.added_before_siffa_end = sum(
            1 for r in kept if (d := _parse_date(r[_I["DATE_COMPET"]])) is not None and d <= stats.siffa_last
        )
    if rapport is not None:
        for e in trace:
            r = e["row"]
            ligne = {"statut": e["statut"], "date": r[_I["DATE_COMPET"]], "competition": r[_I["NOM_COMPET"]], "epreuve": r[_I["NOM_EPREUVE"]],
                     "resultat": r[_I["PERF_FORMATEE"]], "nom": r[_I["NOM"]], "prenom": r[_I["PRENOM"]], "naissance": r[_I["ANNEE_NAISSANCE"]],
                     "categorie": r[_I["CATEG_ATHLETE"]], "club_athle": r[_I["CLUB"]], "licence": r[_I["NO_LICENCE"]], "licence_statut": "",
                     "avant_derniere_date_siffa": "", "siffa_ce_jour_pour_cet_athlete": "", "nb_lignes_siffa_ce_jour": "", "remarque": e.get("remarque", "")}
            if e["statut"] == "DOUBLON_INTERNE":
                ligne["licence_statut"] = "SANS_OBJET"
            if e["statut"] == "DEJA_DANS_SIFFA":
                sr = e["siffa"]
                ligne["licence"], ligne["licence_statut"] = sr[_I["NO_LICENCE"]], "VIA_LIGNE_SIFFA"
                ligne["siffa_ce_jour_pour_cet_athlete"] = f"{sr[_I['NOM_EPREUVE']]} = {sr[_I['PERF_FORMATEE']]}"
            if e["statut"] == "AJOUTEE":
                d = _parse_date(ligne["date"])
                ligne["licence_statut"] = statuts.get(id(r), "DEJA_RENSEIGNEE" if ligne["licence"] else "")
                ligne["avant_derniere_date_siffa"] = "oui" if (d and stats.siffa_last and d <= stats.siffa_last) else "non"
                ligne["siffa_ce_jour_pour_cet_athlete"] = " | ".join(f"{s[_I['NOM_EPREUVE']]} = {s[_I['PERF_FORMATEE']]}" for s in tout.get((e["date"], e["name"]), []))
                ligne["nb_lignes_siffa_ce_jour"] = par_jour.get(e["date"], 0)
                if ligne["licence_statut"] == "ATHLETE_INCONNU_DE_SIFFA":
                    ligne["remarque"] = "athlète absent des exports SI-FFA (première compétition au club ?) " + ligne["remarque"]
                if ligne["avant_derniere_date_siffa"] == "oui":
                    ligne["remarque"] = ("aucune ligne SI-FFA ce jour-là : compétition probablement pas encore dans SI-FFA" if not par_jour.get(e["date"])
                                         else "cet athlète est absent de SI-FFA ce jour-là" if not ligne["siffa_ce_jour_pour_cet_athlete"]
                                         else "SI-FFA a d'autres épreuves de cet athlète ce jour-là, pas celle-ci (nom d'épreuve écrit autrement ?)")
            rapport.append(ligne)
        rapport.sort(key=lambda x: (x["statut"], x["avant_derniere_date_siffa"] != "oui", x["remarque"], _parse_date(x["date"]) or datetime.date.min))
    diag.info(
        f"     base athle.fr : {stats.base_rows} ligne(s) lue(s), "
        f"{stats.base_duplicates_of_siffa} déjà dans SI-FFA, {stats.base_internal_duplicates} en double, "
        f"{stats.base_added} ajoutée(s) (licence retrouvée pour {stats.licences_filled}, "
        f"athlète inconnu de SI-FFA ou homonyme pour {stats.licences_unknown})"
    )
    if stats.added_before_siffa_end:
        diag.warn(
            f"{stats.added_before_siffa_end} ligne(s) de la base athle.fr datée(s) avant la dernière "
            f"date SI-FFA ({stats.siffa_last:%d/%m/%Y}) absente(s) de SI-FFA : à contrôler"
        )
    return [*siffa_rows, *kept], stats
