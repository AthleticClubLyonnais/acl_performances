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


def test_pdf_records_ordre_des_familles_et_saut_de_page(tmp_path):
    """Familles dans l'ordre voulu (sprint, relais, haies, combinées, demi-fond, fond, marche, sauts, lancers), une page chacune."""
    import re

    import pdf_records

    desordre = ["Lancers", "Sauts", "Marche", "Fond et Hors Stade", "1/2 Fond", "Epreuves Combinées", "Haies", "Sprint - Relais", "Sprint", "Divers"]
    recall = [[g, f"Ev{i}", 0, "SE", "10''00", "DUPONT", "2020-06", "Lyon", "v", "", 0, False, 10.0, 1, 0, 0] for i, g in enumerate(desordre)]
    data = {"recall": recall, "built": "2026-12-20"}
    assert list(pdf_records.groupes(data, 0)) == ["Sprint", "Sprint - Relais", "Haies", "Epreuves Combinées", "1/2 Fond", "Fond et Hors Stade", "Marche", "Sauts", "Lancers", "Divers"]
    chemin = tmp_path / "h.pdf"
    assert pdf_records.ecrire_pdf(data, 0, str(chemin)) == 10
    assert len(re.findall(rb"/Type\s*/Page\b", chemin.read_bytes())) == 10      # 10 familles → 10 pages


def test_pdf_prenom_nom_et_equipes():
    """« Nom Prénom » (casse variable) devient « Prénom NOM » ; les équipes de relais perdent catégories et temps."""
    import pdf_records as p

    assert p.prenom_nom("BOUDRY Camille") == "Camille BOUDRY"
    assert p.prenom_nom("SEILLER ANAIS") == "Anais SEILLER"
    assert p.prenom_nom("Le Moizan Thibault") == "Thibault LE MOIZAN"
    assert p.prenom_nom("MARCIANO-MERCIOL MARIE-MADELEINE") == "Marie-Madeleine MARCIANO-MERCIOL"
    assert p.prenom_nom("MARIE - HARDY DIANE") == "Diane MARIE-HARDY"
    assert p.prenom_nom("TEDDE") == "TEDDE" and p.prenom_nom("Athlète anonymisé") == "Athlète anonymisé"
    assert p.noms_relais("SEILLER ANAIS(MIF), LEBRUN LAURA(CAF)") == "Anais SEILLER, Laura LEBRUN"
    assert p.noms_relais("1-DE BONNIERES RAPHAEL/ESM/5000:15'19'',2-SENEE AMBROISE/ESM/10000:32'17''") == "Raphael DE BONNIERES, Ambroise SENEE"
    assert p.noms_relais("WUST Cynthia(SEF) / 5000:17'43'', JULLIAN Valerie(SEF) / 10000:38'40''") == "Cynthia WUST, Valerie JULLIAN"
    # site : tout est conservé (catégories, temps), seul l'ordre prénom / nom change ; déjà « Prénom NOM » : inchangé
    assert p.noms_relais("NLAKU-KOMBO Shirel (CAF/09), PERRIN Rose (CAF/09)", detail=True) == "Shirel NLAKU-KOMBO (CAF/09), Rose PERRIN (CAF/09)"
    assert p.noms_relais("1-DE BONNIERES RAPHAEL/ESM/5000:15'19''", detail=True) == "1-Raphael DE BONNIERES/ESM/5000:15'19''"
    assert p.prenom_nom("Camille BOUDRY") == "Camille BOUDRY" and p.prenom_nom(p.prenom_nom("Seiller Anais")) == "Anais SEILLER"
    assert p.noms_relais("Shirel NLAKU-KOMBO (CAF/09), Rose PERRIN (CAF/09)", detail=True) == "Shirel NLAKU-KOMBO (CAF/09), Rose PERRIN (CAF/09)"


def test_pdf_ordre_des_epreuves_par_distance():
    """Distance croissante (plein air avant salle), relais par longueur totale, poids d'engin croissant, 24 heures après le 100 km."""
    import pdf_records as p

    def ordre(noms, groupe, relais=False):
        return sorted(noms, key=lambda n: p.cle_epreuve(n, groupe, relais))

    assert ordre(["400m", "60m - Salle", "100m", "50m - Salle", "50m", "200m Piste Courte", "200m"], "Sprint") == [
        "50m", "50m - Salle", "60m - Salle", "100m", "200m", "200m Piste Courte", "400m"]
    assert ordre(["Marathon", "24 Heures", "10 Km Route", "100 Km Route", "5 000m", "1/2 Marathon", "Heure Piste"], "Fond et Hors Stade") == [
        "5 000m", "10 Km Route", "Heure Piste", "1/2 Marathon", "Marathon", "100 Km Route", "24 Heures"]
    assert ordre(["4 X 400m", "Relais Medley Sprint (100-200-300-400)", "4 X 100m", "4 X 60m"], "Sprint - Relais", True) == [
        "4 X 60m", "4 X 100m", "Relais Medley Sprint (100-200-300-400)", "4 X 400m"]
    assert ordre(["Marteau (4 kg)", "Poids (6 kg)", "Poids (4 kg)", "Disque (1.5 kg)"], "Lancers") == ["Poids (4 kg)", "Poids (6 kg)", "Disque (1.5 kg)", "Marteau (4 kg)"]
    assert ordre(["Decathlon", "Triathlon", "Heptathlon - Salle"], "Epreuves Combinées") == ["Triathlon", "Heptathlon - Salle", "Decathlon"]


def test_pdf_jaune_6_mois_vert_relais_et_masters(tmp_path):
    """Récent = 3 derniers mois avant la dernière date des données ; le meilleur d'un relais compte ; les masters sont détaillés par catégorie."""
    import pdf_records as p

    assert p.coupe({"last": 20261220, "built": "2026-12-20"}) == 20260920
    assert p.coupe({"last": 20260531, "built": "2026-12-20"}) == 20260228      # fin de mois : jour ramené au dernier jour de février
    assert p.coupe({"last": 20260115, "built": "2026-12-20"}) == 20251015      # passage à l'année précédente
    ligne = lambda ev, cat, v, rel=0: ["Sprint - Relais" if rel else "Sprint", ev, 0, cat, f"{v}", "X Y", "2020-05", "Lyon", "v", 0, rel, 0, v, 1, 0, 0]    # noqa: E731
    assert p.meilleur([ligne("4 X 100m", "JU", 44.1, 1), ligne("4 X 100m", "SE", 42.5, 1), ligne("4 X 100m", "ES", 43.0, 1)]) == 42.5
    assert p.meilleur([ligne("100m", "SE", 10.9), ligne("100m", "JU", 11.2)]) == 10.9
    data = {"built": "2026-12-20", "recall": [ligne("100m", "SE", 10.9), ligne("100m", "M3", 12.5), ligne("100m", "M5", 13.1), ligne("200m", "M3", 25.0)]}
    assert p.colonnes(data, 0) == (["BE", "MI", "CA", "JU", "ES", "SE", "VE"], ["M0", "M1", "M2", "M3", "M4", "M5", "M6", "M7"])
    data["recall"].append(ligne("100m", "M8", 15.0))
    data["recall"].append(ligne("60m", "EA", 9.0))
    assert p.colonnes(data, 0) == (["EA", "BE", "MI", "CA", "JU", "ES", "SE", "VE"], ["M0", "M1", "M2", "M3", "M4", "M5", "M6", "M7", "M8"])
    assert p.ecrire_pdf(data, 0, str(tmp_path / "m.pdf")) == 6      # les 6 records, masters compris


def test_noms_des_records_en_prenom_nom_dans_le_site(tmp_path):
    """Les records (classeur : « Nom Prénom », casse variable) s'écrivent « Prénom NOM » dans les données du site, comme les athlètes."""
    import json

    out = _bronze(tmp_path)
    pipeline.construire_silver(str(out), Diagnostics(echo=False))
    site = tmp_path / "site"
    assert build_site.main(["--silver", str(out / "silver" / "SILVER_performances.csv"), "--records", str(next((out / "bronze" / "records").glob("*.xlsx"))),
                            "--site", str(site), "--force", "--built", "2026-12-20"]) == 0
    texte = (site / "data.js").read_text(encoding="utf-8")
    d = json.loads(texte[texte.find("{"): texte.rstrip().rfind("}") + 1])
    noms = {r[5] for r in d["recall"]}
    assert {"Marc MARTIN", "Anna DUPONT"} <= noms                       # athlètes connus des données : leur écriture exacte
    assert all(n == n.strip() and n.split()[-1].isupper() for n in noms)      # nom de famille en majuscules, à la fin, partout
    assert all(v[1].split()[-1].isupper() for v in d["records"].values())
