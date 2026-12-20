import datetime
import os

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
