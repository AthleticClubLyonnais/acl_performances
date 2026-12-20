"""Fusion athle.fr / SI-FFA (données fictives)."""

from athletics_performance import Diagnostics
from athletics_performance.siffa import SIFFA_COLUMNS, SIFFA_NCOL
from fusion_base_athle import MergeStats, merge_with_siffa


_COL = {n: i for i, n in enumerate(SIFFA_COLUMNS)}


def _mrow(date, last, first, event, perf, real="", club="069106", relay=""):
    r = [""] * (SIFFA_NCOL + 2)
    r[_COL["DATE_COMPET"]] = date
    r[_COL["NOM_EPREUVE"]] = event
    r[_COL["PERF_FORMATEE"]] = perf
    r[_COL["PERF_RELLE_FORMATEE"]] = real
    r[_COL["NOM"]] = last
    r[_COL["PRENOM"]] = first
    r[_COL["NO_CLUB"]] = club
    r[_COL["DETAIL_RELAIS"]] = relay
    return r


def test_merge_siffa_has_priority_and_adds_new_lines():
    siffa = [_mrow("13/12/2026", "DUPONT", "Léa", "60m - Salle / CAF", "7''85")]
    base = [
        _mrow("13/12/2026", "Dupont", "Lea", "60m - Salle / CAF", "7''85"),
        _mrow("19/12/2026", "DUPONT", "Léa", "200m - Salle / CAF", "26''10"),
    ]
    rows, stats = merge_with_siffa(siffa, base)
    assert rows[0] is siffa[0]
    assert [r[_COL["NOM_EPREUVE"]] for r in rows] == [
        "60m - Salle / CAF",
        "200m - Salle / CAF",
    ]
    assert (stats.base_duplicates_of_siffa, stats.base_added) == (1, 1)
    assert stats.siffa_last.isoformat() == "2026-12-13"


def test_merge_name_order_and_hyphens_and_truncated_event():
    long = "Triple Saut en Salle Féminin Cadettes"
    siffa = [_mrow("10/01/2027", "DE LA TOUR", "Anne-Marie", long, "10m50")]
    base = [_mrow("10/01/2027", "Anne Marie", "DE LA TOUR", long[:24], "10m50")]
    rows, stats = merge_with_siffa(siffa, base)
    assert len(rows) == 1 and stats.base_added == 0


def test_merge_same_day_two_runs_keeps_both_when_siffa_has_one():
    siffa = [_mrow("10/01/2027", "DUPONT", "Léa", "60m - Salle", "7''85")]
    base = [
        _mrow("10/01/2027", "DUPONT", "Léa", "60m - Salle", "7''85", club="069106"),
        _mrow("10/01/2027", "DUPONT", "Léa", "60m - Salle", "7''70", club="069106"),
    ]
    rows, stats = merge_with_siffa(siffa, base)
    assert stats.base_duplicates_of_siffa == 1 and stats.base_added == 1
    assert rows[-1][_COL["PERF_FORMATEE"]] == "7''70"


def test_merge_different_writing_of_result_still_matches():
    siffa = [_mrow("10/01/2027", "DUPONT", "Léa", "60m - Salle", "7''8", real="7''85")]
    base = [_mrow("10/01/2027", "DUPONT", "Léa", "60m - Salle", "7''9")]
    rows, stats = merge_with_siffa(siffa, base)
    assert stats.base_duplicates_of_siffa == 1 and len(rows) == 1


def test_merge_internal_duplicates_between_clubs_and_warning():
    siffa = [_mrow("13/12/2026", "A", "B", "60m", "8''00")]
    twin = _mrow("05/12/2026", "DUPONT", "Léa", "60m", "7''85", club="069106")
    twin2 = _mrow("05/12/2026", "DUPONT", "Léa", "60m", "7''85", club="069069")
    d = Diagnostics(echo=False)
    rows, stats = merge_with_siffa(siffa, [twin, twin2], d)
    assert stats.base_internal_duplicates == 1 and stats.base_added == 1
    assert stats.added_before_siffa_end == 1 and d.warnings


def test_merge_relays_match_without_names():
    siffa = [_mrow("13/12/2026", "", "", "4x200m", "1'45''00", relay="X")]
    base = [_mrow("13/12/2026", "", "", "4x200m", "1'45''00", relay="?")]
    rows, stats = merge_with_siffa(siffa, base)
    assert len(rows) == 1


def test_merge_empty_inputs():
    rows, stats = merge_with_siffa([], [])
    assert rows == [] and isinstance(stats, MergeStats) and stats.siffa_last is None


def test_merge_fills_licence_from_siffa_by_name_and_birth_year():
    def with_lic(r, lic, year=""):
        r[_COL["NO_LICENCE"]] = lic
        r[_COL["ANNEE_NAISSANCE"]] = year
        return r

    siffa = [
        with_lic(_mrow("01/12/2026", "MARTIN", "Paul", "60m", "7''50"), "111", "2008"),
        with_lic(_mrow("01/12/2026", "MARTIN", "Paul", "60m", "8''50"), "222", "2010"),
        with_lic(_mrow("01/12/2026", "DUPONT", "Léa", "60m", "7''85"), "333", "2009"),
    ]
    base = [
        with_lic(_mrow("19/12/2026", "MARTIN", "Paul", "200m", "25''0"), "", "2010"),
        with_lic(_mrow("19/12/2026", "MARTIN", "Paul", "300m", "40''0"), "", ""),
        with_lic(_mrow("19/12/2026", "DUPONT", "Léa", "200m", "27''0"), "", ""),
        with_lic(_mrow("19/12/2026", "NOUVEAU", "Max", "200m", "27''0"), "", ""),
    ]
    rows, stats = merge_with_siffa(siffa, base)
    lic = [r[_COL["NO_LICENCE"]] for r in rows[3:]]
    assert lic == ["222", "", "333", ""]
    assert (stats.licences_filled, stats.licences_unknown) == (2, 2)


def test_rapport_ligne_par_ligne():
    """Le rapport dit ce qu'est devenue chaque ligne athle.fr et pourquoi elle est ajoutée."""
    siffa = [_mrow("13/12/2026", "DUPONT", "Léa", "60m - Salle / CAF", "7''85"), _mrow("20/12/2026", "AUTRE", "Zoé", "60m", "8''00")]
    base = [
        _mrow("13/12/2026", "Dupont", "Lea", "60m - Salle / CAF", "7''85"),      # déjà dans SI-FFA
        _mrow("13/12/2026", "Dupont", "Lea", "200m - Salle / CAF", "26''10"),    # autre épreuve le même jour
        _mrow("15/12/2026", "Inconnu", "Max", "100m", "11''00"),                 # jour absent de SI-FFA, athlète inconnu
        _mrow("15/12/2026", "Inconnu", "Max", "100m", "11''00", club="069111"),  # doublon interne
    ]
    rapport = []
    merge_with_siffa(siffa, base, rapport=rapport)
    par = {(r["statut"], r["epreuve"]): r for r in rapport}
    assert set(s for s, _ in par) == {"DEJA_DANS_SIFFA", "AJOUTEE", "DOUBLON_INTERNE"}
    a = par[("AJOUTEE", "200m - Salle / CAF")]
    assert a["avant_derniere_date_siffa"] == "oui" and "60m - Salle / CAF = 7''85" in a["siffa_ce_jour_pour_cet_athlete"]
    assert "nom d'épreuve" in a["remarque"]
    b = par[("AJOUTEE", "100m")]
    assert b["licence_statut"] == "ATHLETE_INCONNU_DE_SIFFA" and "pas encore" in b["remarque"]


def test_pays_entre_parentheses_et_statuts_de_licence():
    """« Carol-Ann (GER) » est rapproché de « Carol-Ann » ; le rapport renseigne la licence pour tous les cas."""
    siffa = [_mrow("13/12/2026", "DUPONT", "Carol-Ann", "60m", "7''85")]
    siffa[0][_COL["NO_LICENCE"]] = "111"
    base = [_mrow("13/12/2026", "DUPONT", "Carol-Ann (GER)", "60m", "7''85"), _mrow("19/12/2026", "DUPONT", "Carol-Ann (GER)", "200m", "26''10")]
    rapport = []
    rows, _ = merge_with_siffa(siffa, base, rapport=rapport)
    assert rows[-1][_COL["PRENOM"]] == "Carol-Ann" and rows[-1][_COL["NATIONALITE"]] == "GER" and rows[-1][_COL["NO_LICENCE"]] == "111"
    assert {(r["statut"], r["licence_statut"]) for r in rapport} == {("DEJA_DANS_SIFFA", "VIA_LIGNE_SIFFA"), ("AJOUTEE", "RETROUVEE")}


def test_performance_en_salle_listee_deux_fois_par_athle():
    """« Triple saut » et « Triple saut - Salle » au même résultat, même jour : seule la salle est conservée."""
    siffa = [_mrow("06/12/2026", "DUPONT", "Léa", "60m", "8''00")]
    base = [
        _mrow("18/12/2026", "FONTEP", "Jadlynn", "Triple saut / TCF", "10m63"),
        _mrow("18/12/2026", "FONTEP", "Jadlynn", "Triple saut - Salle / TCF", "10m63"),
        _mrow("19/12/2026", "FONTEP", "Jadlynn", "Longueur / TCF", "4m58"),          # pas de doublon en salle : gardée
    ]
    rapport = []
    rows, stats = merge_with_siffa(siffa, base, rapport=rapport)
    assert [r[_COL["NOM_EPREUVE"]] for r in rows[1:]] == ["Triple saut - Salle / TCF", "Longueur / TCF"]
    assert stats.base_internal_duplicates == 1
    assert [r["statut"] for r in rapport if "salle" in r["remarque"]] == ["DOUBLON_INTERNE"]
