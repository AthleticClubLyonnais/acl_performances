"""Records Masters dérivés des données (build/records_masters.py)."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "build"))

from athletics_performance.club_records import ClubRecord  # noqa: E402
from records_masters import completer_masters, regrouper_m0  # noqa: E402


def _rec(cat, perf="10'00''", val=600.0, ath="Ancien X", exists=True):
    return ClubRecord(event="5 Km Route", sex="M", category=cat, exists=exists, performance=perf, value=val, value_comp=None, athlete=ath,
                      date_record="2010-05", place="Lyon", exact_date=None, group="Fond et Hors Stade", unit="s", better_is="min",
                      is_relay=False, is_individual=True, mixed=False, verification="RETROUVE SIFFA", key=f"k-{cat}")


# ligne : [épreuve, sexe, catégorie, valeur, date, athlète, lieu, vent, club, points, niveau, en attente]
def _ligne(cat, val, date=20250914, ath=0, vent=0, attente=0):
    return [0, 0, cat, val, date, ath, 0, vent, 1, 0, 0, attente]


def _lancer(recs, rows):
    textes = [f"{r[3]:.0f}" for r in rows]
    return completer_masters(recs, rows, textes, {"5 Km Route": 0}, {"a": [0, "Paul DURAND"], "b": [1, "Marc MARTIN"]}, {"Lyon": 0}, {"5 Km Route": True})


def test_tranches_absentes_ajoutees_depuis_les_donnees():
    recs = [_rec("VE", val=1000.0), _rec("SE")]
    rows = [_ligne("M3", 1100.0, ath=0), _ligne("M3", 1090.0, ath=1), _ligne("M5", 1200.0), _ligne("M4", 900.0, vent=2), _ligne("SE", 800.0)]
    sortie, n_tr, n_ve = _lancer(recs, rows)
    par = {r.category: r for r in sortie}
    assert n_tr == 2 and set(par) == {"VE", "SE", "M3", "M5"}      # M4 : vent irrégulier ; SE : pas une tranche
    assert par["M3"].value == 1090.0 and par["M3"].athlete == "Marc MARTIN"       # le meilleur de la tranche
    assert par["M3"].date_record == "2025-09" and par["M3"].exact_date == "14/09/2025"
    assert par["VE"].value == 1000.0 and n_ve == 0       # le record VE du classeur reste meilleur : conservé


def test_tranche_du_classeur_jamais_remplacee():
    recs = [_rec("VEM3", val=1000.0, ath="Classeur")]
    sortie, n_tr, _ = _lancer(recs, [_ligne("M3", 900.0)])
    assert n_tr == 0 and next(r for r in sortie if r.category == "VEM3").athlete == "Classeur"


def test_record_masters_releve_au_meilleur_des_tranches_ou_cree():
    recs = [_rec("VE", val=1200.0, ath="Vieux PDF")]
    sortie, _, n_ve = _lancer(recs, [_ligne("M2", 1000.0, ath=1)])
    ve = next(r for r in sortie if r.category == "VE")
    assert n_ve == 1 and ve.value == 1000.0 and ve.athlete == "Marc MARTIN" and ve.key == ""
    # sans VE dans le classeur (10 km route) : il est créé
    sortie, _, n_ve = _lancer([_rec("SE")], [_ligne("M1", 1000.0)])
    assert n_ve == 1 and any(r.category == "VE" and r.value == 1000.0 for r in sortie)


def test_la_liste_du_classeur_n_est_pas_modifiee():
    recs = [_rec("VE", val=1200.0)]
    _lancer(recs, [_ligne("M2", 1000.0)])
    assert len(recs) == 1 and recs[0].value == 1200.0 and recs[0].key == "k-VE"


# ───────── M0 (35-39 ans) regroupés avec les seniors ─────────
MN = {"5 Km Route": True}


def test_m0_du_classeur_rejoint_les_seniors():
    # meilleur que le record SE : il le remplace, en gardant la clé SE (mémoire des records)
    recs = [_rec("SE", val=700.0), _rec("VEM0", val=650.0, ath="Trente Sept")]
    sortie, n_se, _ = regrouper_m0(recs, lambda nom: None, MN)
    assert [(r.category, r.value, r.athlete, r.key) for r in sortie] == [("SE", 650.0, "Trente Sept", "k-SE")] and n_se == 1
    # moins bon : il disparaît simplement ; sans record SE : il le devient
    sortie, n_se, _ = regrouper_m0([_rec("SE", val=600.0), _rec("VEM0", val=650.0)], lambda nom: None, MN)
    assert [(r.category, r.value) for r in sortie] == [("SE", 600.0)] and n_se == 0
    sortie, _, _ = regrouper_m0([_rec("VEM0", val=650.0)], lambda nom: None, MN)
    assert [r.category for r in sortie] == ["SE"]


def test_record_masters_etabli_par_un_m0_est_ecarte():
    recs = [_rec("SE", val=600.0), _rec("VE", val=650.0, ath="Trente Sept")]      # mai 2010
    sortie, _, n_ve = regrouper_m0(recs, lambda nom: 1973, MN)        # 37 ans : M0
    assert n_ve == 1 and [r.category for r in sortie] == ["SE"]
    for naissance in (1968, None):        # 42 ans (M1) ou âge inconnu : conservé
        sortie, _, n_ve = regrouper_m0(recs, lambda nom, n=naissance: n, MN)
        assert n_ve == 0 and [r.category for r in sortie] == ["SE", "VE"]
