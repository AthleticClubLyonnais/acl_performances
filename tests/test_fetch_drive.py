import fetch_drive as fd


def f(name, modified="2026-12-01T00:00:00Z", mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"):
    return {"id": name, "name": name, "mimeType": mime, "modifiedTime": modified}


def test_latest_copy_wins_over_dated_ones():
    files = [f("acl_records_club_20261201.xlsx"), f("acl_records_club_latest.xlsx"), f("acl_records_club_20261210.xlsx")]
    assert fd.choisir_records(files)["name"] == "acl_records_club_latest.xlsx"


def test_most_recent_dated_copy_without_latest_and_old_names_accepted():
    files = [f("acl_records_club_20261201.xlsx"), f("records_club_ACL_20261210_v2.xlsx"), f("autre.xlsx")]
    assert fd.choisir_records(files)["name"] == "records_club_ACL_20261210_v2.xlsx"


def test_none_when_no_workbook():
    assert fd.choisir_records([f("notes.txt", mime="text/plain")]) is None
