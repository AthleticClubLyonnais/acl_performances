import datetime
import os

import pytest

import bronze
import drive_io
from openpyxl import load_workbook

from athletics_performance.siffa import SIFFA_COLUMNS


def f(name, modified="2026-12-01T00:00:00Z", mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"):
    return {"id": name, "name": name, "mimeType": mime, "modifiedTime": modified}


def test_latest_copy_wins_over_dated_ones():
    files = [f("acl_records_club_20261201.xlsx"), f("acl_records_club_latest.xlsx"), f("acl_records_club_20261210.xlsx")]
    assert bronze.choisir_records(files)["name"] == "acl_records_club_latest.xlsx"


def test_most_recent_dated_copy_without_latest_and_old_names_accepted():
    files = [f("acl_records_club_20261201.xlsx"), f("records_club_ACL_20261210_v2.xlsx"), f("autre.xlsx")]
    assert bronze.choisir_records(files)["name"] == "records_club_ACL_20261210_v2.xlsx"


def test_none_when_no_workbook():
    assert bronze.choisir_records([f("notes.txt", mime="text/plain")]) is None


class Hist:
    def __init__(self, n):
        self.unreadable = 0
        self._n = n

    def to_siffa_rows(self, club_id="", origin=""):
        return [[str(i)] * 76 + ["x", ""] for i in range(self._n)]


def test_one_workbook_per_club_with_76_columns_and_no_licence(monkeypatch, tmp_path):
    monkeypatch.setattr(bronze, "fetch_base_athle", lambda numero, since, until, **kw: Hist(3))
    comptes = bronze.lire_base_athle(str(tmp_path), 4, aujourdhui=datetime.date(2026, 12, 20))
    assert comptes == {"ACL": 3, "ACT": 3, "ACD": 3, "ACM": 3}
    noms = sorted(os.listdir(tmp_path / "bronze" / "base_athle"))
    assert noms == ["ACDardilly_performances_base_athle_latest.xlsx", "ACLyonnais_performances_base_athle_latest.xlsx",
                    "ACMeyzieu_performances_base_athle_latest.xlsx", "ACTassin_performances_base_athle_latest.xlsx"]
    ws = load_workbook(tmp_path / "bronze" / "base_athle" / noms[1]).active
    entete = [c.value for c in ws[1]]
    assert entete == list(SIFFA_COLUMNS) and "LICENCE" not in entete and ws.max_row == 4


def test_failure_of_one_club_does_not_stop_the_others(monkeypatch, tmp_path):
    def faux(numero, since, until, **kw):
        if numero == "069104":
            raise ConnectionError("403")
        return Hist(1)

    monkeypatch.setattr(bronze, "fetch_base_athle", faux)
    comptes = bronze.lire_base_athle(str(tmp_path), 4)
    assert comptes["ACD"] == -1 and comptes["ACL"] == 1
    assert not (tmp_path / "bronze" / "base_athle" / "ACDardilly_performances_base_athle_latest.xlsx").exists()


def test_hash_changes_with_content(tmp_path):
    (tmp_path / "a.csv").write_text("1")
    h1 = bronze.empreinte_dossier(str(tmp_path))
    (tmp_path / "a.csv").write_text("2")
    assert bronze.empreinte_dossier(str(tmp_path)) != h1


def test_env_file_does_not_override_existing_variables(monkeypatch, tmp_path):
    (tmp_path / ".env").write_text('# commentaire\nGDRIVE_X=depuis_fichier\nGDRIVE_Y="guillemets"\n')
    monkeypatch.setenv("GDRIVE_X", "deja")
    monkeypatch.delenv("GDRIVE_Y", raising=False)
    drive_io.charger_env(str(tmp_path / ".env"))
    assert os.environ["GDRIVE_X"] == "deja" and os.environ["GDRIVE_Y"] == "guillemets"
    monkeypatch.delenv("GDRIVE_Y")


def test_completer_colonnes(tmp_path):
    """Un ancien classeur sans perf_num_comp / date_exacte est complété sans perdre ses données."""
    from openpyxl import Workbook, load_workbook

    import memoire_records
    from athletics_performance.club_records import RECORDS_REQUIRED_COLUMNS

    f = tmp_path / "ancien.xlsx"
    wb = Workbook()
    ws = wb.active
    ws.title = "Records"
    cols = [c for c in RECORDS_REQUIRED_COLUMNS if c not in ("perf_num_comp", "date_exacte")]
    ws.append(cols)
    ws.append(["x"] * len(cols))
    wb.create_sheet("Verification")
    wb.save(f)
    assert memoire_records.completer_colonnes(str(f)) == ["perf_num_comp", "date_exacte"]
    wb2 = load_workbook(f)
    assert [c.value for c in wb2["Records"][1]][-2:] == ["perf_num_comp", "date_exacte"] and "Verification" in wb2.sheetnames
    assert memoire_records.completer_colonnes(str(f)) == []


def test_copie_drive_reprise_quand_athle_fr_est_bloque(tmp_path, monkeypatch):
    """athle.fr illisible : la dernière copie du dossier PERFORMANCES_BASE_ATHLE est reprise (la plus récente si plusieurs)."""
    import bronze
    import drive_io

    nom = bronze.nom_classeur_base("ACL")
    fichiers = [{"id": "1", "name": nom, "modifiedTime": "2026-12-10T10:00:00Z"}, {"id": "2", "name": nom, "modifiedTime": "2026-12-18T10:00:00Z"},
                {"id": "3", "name": "autre.xlsx", "modifiedTime": "2026-12-19T10:00:00Z"}]
    pris = []
    monkeypatch.setattr(drive_io, "lister", lambda s, d: fichiers)
    monkeypatch.setattr(drive_io, "telecharger", lambda s, f, dest, export=False: (pris.append(f["id"]), open(dest, "wb").write(b"x")))
    assert bronze.recuperer_copies_drive(None, "dossier", str(tmp_path), ["ACL", "ACT"]) == {"ACL": "2026-12-18"}      # ACT : pas de copie
    assert pris == ["2"] and (tmp_path / "bronze" / "base_athle" / nom).is_file()


def test_reprises_sur_erreur_passagere():
    import urllib.error

    appels, attentes = [], []

    def capricieux(url):
        appels.append(url)
        if len(appels) < 3:
            raise urllib.error.URLError("timed out")
        return "<html/>"

    assert bronze.avec_reprises(capricieux, essais=3, attente=5, dormir=attentes.append)("u") == "<html/>"
    assert len(appels) == 3 and attentes == [5, 10]


def test_pas_de_reprise_sur_refus_explicite_ni_apres_le_dernier_essai():
    import urllib.error

    n = []

    def refuse(url):
        n.append(1)
        raise urllib.error.HTTPError(url, 403, "Forbidden", {}, None)

    with pytest.raises(urllib.error.HTTPError):
        bronze.avec_reprises(refuse, essais=3, attente=0, dormir=lambda s: None)("u")
    assert len(n) == 1       # 403 : un seul essai

    def coupe(url):
        n.append(1)
        raise TimeoutError("délai")

    n.clear()
    with pytest.raises(TimeoutError):
        bronze.avec_reprises(coupe, essais=3, attente=0, dormir=lambda s: None)("u")
    assert len(n) == 3


def test_pipeline_athle_seulement_depose_sans_construire(tmp_path, monkeypatch):
    import pipeline

    deposes = []
    monkeypatch.setattr(pipeline.drive_io, "charger_env", lambda: None)
    monkeypatch.setattr(pipeline.drive_io, "session", lambda ecriture=False: object())
    monkeypatch.setattr(pipeline.drive_io, "deposer", lambda s, dossier, chemin, nom=None: deposes.append((dossier, os.path.basename(chemin))))
    monkeypatch.setenv("GDRIVE_BASE_ATHLE_FOLDER_ID", "dossier-base")
    classeur = tmp_path / "bronze" / "base_athle"
    classeur.mkdir(parents=True)
    for e in ("ACL", "ACT"):
        (classeur / bronze.nom_classeur_base(e)).write_text("x")
    monkeypatch.setattr(pipeline.bronze, "lire_base_athle", lambda *a, **k: {"ACL": 12, "ACT": 3})
    monkeypatch.setattr(pipeline, "construire_silver", lambda *a, **k: pytest.fail("rien ne doit être construit"))
    assert pipeline.main(["--athle-seulement", "--out", str(tmp_path)]) == 0
    assert sorted(d[1] for d in deposes) == sorted(bronze.nom_classeur_base(e) for e in ("ACL", "ACT"))
    assert all(d[0] == "dossier-base" for d in deposes)
    # un club illisible : code de sortie 1 et rien de déposé pour lui
    deposes.clear()
    monkeypatch.setattr(pipeline.bronze, "lire_base_athle", lambda *a, **k: {"ACL": 12, "ACT": -1})
    assert pipeline.main(["--athle-seulement", "--out", str(tmp_path)]) == 1
    assert [d[1] for d in deposes] == [bronze.nom_classeur_base("ACL")]


class _Hist:
    def __init__(self, n, illisibles=0):
        self.results, self.unreadable = [object()] * n, illisibles

    def to_siffa_rows(self, club_id=""):
        return [["x"]] * len(self.results)


def _lire_avec(monkeypatch, tmp_path, hists):
    suite = iter(hists)
    monkeypatch.setattr(bronze, "fetch_base_athle", lambda *a, **k: next(suite))
    monkeypatch.setattr(bronze, "ecrire_classeur", lambda lignes, chemin: open(chemin, "w").write("x"))
    clubs = [("1", "ACL"), ("2", "ACT"), ("3", "ACD"), ("4", "ACM")]
    return bronze.lire_base_athle(str(tmp_path), 4, fetcher=lambda u: "", pause=0, clubs=clubs, aujourdhui=datetime.date(2026, 12, 20))


def test_page_recue_mais_illisible_n_ecrase_pas_le_drive(tmp_path, monkeypatch):
    comptes = _lire_avec(monkeypatch, tmp_path, [_Hist(40, 2), _Hist(0, 12), _Hist(3, 9), _Hist(0)])
    assert comptes == {"ACL": 40, "ACT": -1, "ACD": -1, "ACM": 0}      # ACT : tout illisible ; ACD : majorité illisible ; ACM : simple accalmie
    assert not (tmp_path / "bronze" / "base_athle" / bronze.nom_classeur_base("ACT")).exists()


def test_aucun_resultat_nulle_part_est_traite_comme_un_echec(tmp_path, monkeypatch):
    comptes = _lire_avec(monkeypatch, tmp_path, [_Hist(0), _Hist(0), _Hist(0), _Hist(0)])
    assert set(comptes.values()) == {-1}
    assert not list((tmp_path / "bronze" / "base_athle").glob("*.xlsx"))
