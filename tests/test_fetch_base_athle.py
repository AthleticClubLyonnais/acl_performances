import datetime
import os

import fetch_base_athle as fb


class FakeHistory:
    def __init__(self, n, unreadable=0):
        self.results = [object()] * n
        self.unreadable = unreadable


def _patch(monkeypatch, counts):
    ecrits = []

    def fake_fetch(numero, since, until, **kw):
        n = counts[numero]
        if isinstance(n, Exception):
            raise n
        return FakeHistory(n)

    def fake_write(results, path, club_id="", origin=""):
        ecrits.append((path, club_id, origin, len(results)))
        with open(path, "w") as f:
            f.write(f"{club_id};{origin};{len(results)}\n")
        return len(results)

    monkeypatch.setattr(fb, "fetch_base_athle", fake_fetch)
    monkeypatch.setattr(fb, "write_siffa_csv", fake_write)
    return ecrits


def test_one_csv_per_club_with_rows_and_failures_do_not_stop(monkeypatch, tmp_path):
    ecrits = _patch(monkeypatch, {"069106": 12, "069069": 0, "069104": ConnectionError("403"), "069111": 3})
    out = tmp_path / "base"
    comptes = fb.lire_clubs(str(out), datetime.date(2026, 12, 1), datetime.date(2026, 12, 19))
    assert comptes == {"ACL": 12, "ACT": 0, "ACD": -1, "ACM": 3}
    assert sorted(os.path.basename(e[0]) for e in ecrits) == ["base_athle_ACL_069106.csv", "base_athle_ACM_069111.csv"]
    assert {e[2] for e in ecrits} == {"ACL", "ACM"}   # étiquette de club écrite dans la colonne LICENCE


def test_old_files_are_removed_before_a_run(monkeypatch, tmp_path):
    out = tmp_path / "base"
    out.mkdir()
    (out / "base_athle_ACL_069106.csv").write_text("ancien")
    _patch(monkeypatch, {"069106": 0, "069069": 0, "069104": 0, "069111": 0})
    fb.lire_clubs(str(out), datetime.date(2026, 12, 1), datetime.date(2026, 12, 19))
    assert not list(out.glob("*.csv"))


def test_hash_changes_with_content(tmp_path):
    (tmp_path / "a.csv").write_text("1")
    h1 = fb.empreinte(str(tmp_path))
    (tmp_path / "a.csv").write_text("2")
    assert fb.empreinte(str(tmp_path)) != h1
    assert fb.empreinte(str(tmp_path / "absent")) == fb.empreinte(str(tmp_path / "absent2"))
