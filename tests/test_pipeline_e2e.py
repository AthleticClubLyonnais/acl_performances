"""Chaîne bronze → silver → gold → pages, sur des données fictives (aucun réseau)."""

import memoire_records
import os

import bronze
import build_site
import pipeline
import silver
from athletics_performance import Diagnostics

from siffa_fixtures import record_row, siffa_line, write_export, write_records_workbook

CLUB = "ATHLETIC CLUB DU LYONNAIS"


def _bronze(tmp_path):
    out = tmp_path / "out"
    siffa = out / "bronze" / "siffa"
    siffa.mkdir(parents=True)
    # export SI-FFA récent : déjà sans colonne LICENCE
    write_export(siffa, "ACL_2027", [
        siffa_line(date="06/12/2026", last="DUPONT", first="Anna", licence="1234567", perf="11''50", club=CLUB, with_licence=False),
        siffa_line(date="06/12/2026", last="MARTIN", first="Marc", sex="M", licence="7654321", perf="10''90", club=CLUB, with_licence=False),
    ], with_licence=False)
    # base athle.fr : une ligne déjà dans SI-FFA, une nouvelle, un athlète inconnu de SI-FFA
    def ligne(**kw):
        return siffa_line(licence="", club=CLUB, with_licence=False, **kw).split(";")

    bronze.ecrire_classeur([
        ligne(date="06/12/2026", last="Dupont", first="Anna", perf="11''50"),
        ligne(date="19/12/2026", last="Dupont", first="Anna", perf="23''40", code="200", event="200m"),
        ligne(date="19/12/2026", last="NOUVEAU", first="Zoé", perf="12''30"),
    ], str(out / "bronze" / "base_athle" / bronze.nom_classeur_base("ACL")))
    rec = out / "bronze" / "records"
    rec.mkdir(parents=True)
    write_records_workbook(rec / "acl_records_club_20261201.xlsx", [
        record_row(cle="a", athlete="MARC MARTIN", performance="10''90", perf_num=10.9, date_record="2026-12"),
        record_row(cle="b", sexe="Femme", athlete="ANNA DUPONT", performance="11''50", perf_num=11.5, date_record="2026-12"),
        record_row(cle="c", sexe="Femme", categorie="JU", athlete="VIEILLE LÉGENDE", performance="11''90", perf_num=11.9, date_record="1985", verification="NON RETROUVE"),
    ])
    return out


def test_pipeline_layers(tmp_path):
    out = _bronze(tmp_path)
    pipeline.construire_silver(str(out), Diagnostics(echo=False))
    rows = silver.lire(str(out / "silver" / "SILVER_performances.csv"))
    prov = [r[silver.SRC] for r in rows]
    assert prov.count("SIFFA") == 2 and prov.count("BASE ATHLE") == 2      # la ligne déjà dans SI-FFA est écartée
    assert all(r[silver.ORIGINE] == "ACL" for r in rows)                    # LICENCE (club) attribuée à l'étape silver
    anna = [r for r in rows if r[31] == "Dupont" or r[31] == "DUPONT"]
    assert {r[37] for r in anna} == {"1234567"}                             # licence reprise de SI-FFA pour la ligne athle.fr

    site, gold = tmp_path / "site", out / "gold" / "g.xlsx"
    code = build_site.main(["--silver", str(out / "silver" / "SILVER_performances.csv"), "--records", str(next((out / "bronze" / "records").glob("*.xlsx"))),
                            "--site", str(site), "--gold", str(gold), "--force", "--built", "2026-12-20"])
    assert code == 0
    assert {p.name for p in site.iterdir()} >= {"index.html", "stade.html", "horsstade.html", "records.html", "data.js", "athlete.html"}
    assert 'data-page="records"' in (site / "records.html").read_text(encoding="utf-8")
    assert "window.ACL_DATA=" in (site / "data.js").read_text(encoding="utf-8")
    assert "__PAGE__" not in (site / "index.html").read_text(encoding="utf-8")
    assert gold.is_file()

    # le silver s'est enrichi des records historiques (record de 1985 sans performance retrouvée)
    rows = silver.lire(str(out / "silver" / "SILVER_performances.csv"))
    assert [r[silver.SRC] for r in rows].count("RECORD HISTORIQUE") >= 1
    # rejouable : un second passage ne duplique pas les records historiques
    build_site.main(["--silver", str(out / "silver" / "SILVER_performances.csv"), "--records", str(next((out / "bronze" / "records").glob("*.xlsx"))),
                     "--site", str(site), "--force"])
    assert [r[silver.SRC] for r in silver.lire(str(out / "silver" / "SILVER_performances.csv"))].count("RECORD HISTORIQUE") == [r[silver.SRC] for r in rows].count("RECORD HISTORIQUE")
    os.environ.pop("X", None)


def test_old_licence_column_is_ignored_when_present(tmp_path):
    """Les anciens exports portent encore LICENCE : le silver la recalcule avec ses règles."""
    out = tmp_path / "out"
    siffa = out / "bronze" / "siffa"
    siffa.mkdir(parents=True)
    write_export(siffa, "ACL_2020", [siffa_line(date="01/10/2019", last="X", first="Y", licence="1", club="AC TASSIN", origin="ACT")])
    pipeline.construire_silver(str(out), Diagnostics(echo=False))
    r = silver.lire(str(out / "silver" / "SILVER_performances.csv"))[0]
    assert r[silver.ORIGINE] == "ACT" and r[silver.SRC] == "SIFFA"


def test_default_club_depends_on_season():
    mk = lambda date: [""] * 78 if False else None  # noqa: E731
    rows = []
    for d in ("01/10/2018", "01/10/2019", "15/05/2021"):      # saisons 2019, 2020, 2021
        r = [""] * 78
        r[1] = d
        rows.append(r)
    silver.attribuer_clubs(rows)
    assert [r[silver.ORIGINE] for r in rows] == ["ACT", "ACL", "ACL"]
    assert mk is not None


def test_school_named_tassin_is_not_the_section():
    r = [""] * 78
    r[1], r[silver.ORIGINE] = "01/10/2025", "ACT"
    r[silver._I["CLUB"]], r[silver._I["NO_CLUB"]] = "Col Tassin La Demi Lune", "069999"
    silver.attribuer_clubs([r])
    assert r[silver.ORIGINE] == "ACL"


def test_relay_club_from_relayers():
    solo = [""] * 78
    solo[1], solo[silver._I["NOM"]], solo[silver._I["PRENOM"]], solo[silver.ORIGINE] = "01/12/2025", "BERNARD", "Luc", "ACD"
    relais = [""] * 78
    relais[1], relais[silver._I["DETAIL_RELAIS"]] = "02/12/2025", "Luc BERNARD, Paul X"
    silver.attribuer_clubs([solo, relais])
    assert relais[silver.ORIGINE] == "ACD"


def test_pdf_records(tmp_path):
    """Les PDF des records (hommes / femmes / mixtes) sont produits pour les sexes qui ont des records."""
    import pdf_records
    data = {"built": "2026-12-20", "recall": [
        ["Courses", "100m", 1, "SE", "11''50", "ANNA DUPONT", "2026-12", "Lyon", "", 0, 0, 1, 11.5, 1, 1, 0],
        ["Courses", "100m", 1, "JU", "11''90", "VIEILLE LEGENDE", "1985", "Lyon", "n", 0, 0, 1, 11.9, 1, 1, 0]]}
    res = pdf_records.ecrire_tous(data, str(tmp_path / "pdf"))
    assert list(res) == ["Records-ACL-Femmes.pdf"] and res["Records-ACL-Femmes.pdf"] == 2
    assert (tmp_path / "pdf" / "Records-ACL-Femmes.pdf").read_bytes().startswith(b"%PDF")


def test_memoire_records(tmp_path):
    """Le CSV de mémoire reprend les records mis à jour ; relu comme base, il redonne les mêmes records."""
    import csv

    out = _bronze(tmp_path)
    pipeline.construire_silver(str(out), Diagnostics(echo=False))
    base = str(next((out / "bronze" / "records").glob("*.xlsx")))
    mem = out / "gold" / "GOLD_records_club_ACL.csv"
    args = ["--silver", str(out / "silver" / "SILVER_performances.csv"), "--site", str(tmp_path / "site"), "--force", "--built", "2026-12-20"]
    assert build_site.main([*args, "--records", base, "--memoire", str(mem)]) == 0
    lignes = list(csv.DictReader(open(mem, encoding="utf-8"), delimiter=";"))
    par = {r["cle"]: r for r in lignes}
    assert par["a"]["verification"] == "RETROUVE SIFFA"          # record de Marc Martin retrouvé dans SI-FFA
    assert par["b"]["verification"] == "RETROUVE SIFFA"          # record d'Anna Dupont : la ligne SI-FFA l'emporte sur la copie athle.fr
    assert par["c"]["verification"] == "NON RETROUVE"            # ancien record absent des données : reste historique
    # relecture depuis la mémoire : même résultat, fichier identique
    base2 = tmp_path / "base2.xlsx"
    memoire_records.csv_vers_classeur(str(mem), str(base2))
    mem2 = out / "gold" / "GOLD_records_club_2.csv"
    assert build_site.main([*args, "--records", str(base2), "--memoire", str(mem2)]) == 0
    assert mem.read_text(encoding="utf-8") == mem2.read_text(encoding="utf-8")


def test_verification_recalculee_et_epreuves_normalisees(tmp_path):
    """Un statut « NON RETROUVE » périmé du classeur est corrigé par les données du jour ; une épreuve écrite de deux façons est unifiée."""
    import csv

    out = _bronze(tmp_path)
    rec = next((out / "bronze" / "records").glob("*.xlsx"))
    rec.unlink()
    write_records_workbook(rec, [
        record_row(cle="a", athlete="MARC MARTIN", performance="10''90", perf_num=10.9, date_record="2026-12", verification="NON RETROUVE"),
        record_row(cle="b", sexe="Femme", athlete="ANNA DUPONT", performance="11''50", perf_num=11.5, date_record="2026-12", epreuve="100M"),
        record_row(cle="c", sexe="Femme", categorie="JU", athlete="VIEILLE LÉGENDE", performance="11''90", perf_num=11.9, date_record="1985", verification="NON RETROUVE"),
    ])
    pipeline.construire_silver(str(out), Diagnostics(echo=False))
    mem, rapport = out / "gold" / "GOLD_records_club_ACL.csv", out / "gold" / "rapport.csv"
    assert build_site.main(["--silver", str(out / "silver" / "SILVER_performances.csv"), "--records", str(rec), "--memoire", str(mem),
                            "--rapport", str(rapport), "--site", str(tmp_path / "site"), "--force", "--built", "2026-12-20"]) == 0
    par = {r["cle"]: r for r in csv.DictReader(open(mem, encoding="utf-8"), delimiter=";")}
    assert par["a"]["verification"] == "RETROUVE SIFFA"
    assert {r["epreuve"] for r in par.values()} == {"100m"}
    rapporte = open(rapport, encoding="utf-8-sig").read()
    assert "MARC MARTIN" not in rapporte.upper()          # plus dans le rapport des « non retrouvés »
    assert "LÉGENDE" in rapporte.upper() or "LEGENDE" in rapporte.upper()


def test_record_recent_sans_correspondance_marque_hors_siffa(tmp_path):
    """Un record daté après le dernier export SI-FFA et sans ligne correspondante porte l'étoile (NON RETROUVE)."""
    import csv

    out = _bronze(tmp_path)
    rec = next((out / "bronze" / "records").glob("*.xlsx"))
    rec.unlink()
    write_records_workbook(rec, [
        record_row(cle="a", athlete="MARC MARTIN", performance="10''90", perf_num=10.9, date_record="2026-12"),
        record_row(cle="z", sexe="Femme", categorie="CA", athlete="ZOE NOUVEAU", performance="12''10", perf_num=12.1, date_record="2026-12", date_exacte="19/12/2026"),
    ])
    pipeline.construire_silver(str(out), Diagnostics(echo=False))
    mem = out / "gold" / "GOLD_records_club_ACL.csv"
    assert build_site.main(["--silver", str(out / "silver" / "SILVER_performances.csv"), "--records", str(rec), "--memoire", str(mem),
                            "--site", str(tmp_path / "site"), "--force", "--built", "2026-12-20"]) == 0
    par = {r["cle"]: r for r in csv.DictReader(open(mem, encoding="utf-8"), delimiter=";")}
    assert par["z"]["verification"] == "NON RETROUVE"      # 12''10 ≠ 12''30 lu sur athle.fr, et après le 06/12/2026
    assert par["a"]["verification"] == "RETROUVE SIFFA"


def test_record_egal_a_une_perf_athle_fr_seule_porte_l_etoile(tmp_path):
    """Record du classeur identique à une performance lue sur athle.fr seulement (pas dans SI-FFA) : étoile dans la page et la mémoire."""
    import csv

    out = _bronze(tmp_path)
    rec = next((out / "bronze" / "records").glob("*.xlsx"))
    rec.unlink()
    write_records_workbook(rec, [
        record_row(cle="w", epreuve="200m", sexe="Femme", athlete="ANNA DUPONT", performance="23''40", perf_num=23.4, date_record="2026-12"),
    ])
    pipeline.construire_silver(str(out), Diagnostics(echo=False))
    mem, site = out / "gold" / "GOLD_records_club_ACL.csv", tmp_path / "site"
    assert build_site.main(["--silver", str(out / "silver" / "SILVER_performances.csv"), "--records", str(rec), "--memoire", str(mem),
                            "--site", str(site), "--force", "--built", "2026-12-20", "--data-json", str(tmp_path / "d.json")]) == 0
    par = {r["cle"]: r for r in csv.DictReader(open(mem, encoding="utf-8"), delimiter=";")}
    assert par["w"]["verification"] == "NON RETROUVE"
    import json
    data = json.load(open(tmp_path / "d.json", encoding="utf-8"))
    assert [r[8] for r in data["recall"]] == ["n"]


def test_version_du_site_dans_les_pages(tmp_path):
    out = _bronze(tmp_path)
    pipeline.construire_silver(str(out), Diagnostics(echo=False))
    site = tmp_path / "site"
    assert build_site.main(["--silver", str(out / "silver" / "SILVER_performances.csv"), "--records", str(next((out / "bronze" / "records").glob("*.xlsx"))),
                            "--site", str(site), "--force", "--built", "2026-12-20", "--site-version", "v1.2.3"]) == 0
    assert '"siteVersion":"v1.2.3"' in (site / "data.js").read_text(encoding="utf-8")
    html = (site / "index.html").read_text(encoding="utf-8")
    assert '<meta name="acl-version" content="v1.2.3">' in html and 'id="ver"' in html
