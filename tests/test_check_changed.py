import check_changed as cc


def test_combined_hash_depends_on_both_sources():
    assert cc.empreinte_combinee("a", "b") != cc.empreinte_combinee("a", "c")
    assert cc.empreinte_combinee("a", "b") != cc.empreinte_combinee("x", "b")


def test_no_url_always_rebuilds():
    assert cc.page_a_change("", "abc")


def test_unchanged_when_page_carries_the_same_hash():
    page = '<meta name="acl-build" content="rows=1;last=2;events=3;inputs=abc123">'
    assert not cc.page_a_change("http://x", "abc123", lire_page=lambda u: page)
    assert cc.page_a_change("http://x", "ffffff", lire_page=lambda u: page)


def test_unreadable_page_rebuilds():
    def boom(u):
        raise OSError("down")

    assert cc.page_a_change("http://x", "abc", lire_page=boom)


def test_page_without_meta_rebuilds():
    assert cc.page_a_change("http://x", "abc", lire_page=lambda u: "<html></html>")


def test_main_writes_combined_hash_and_output(tmp_path, monkeypatch):
    (tmp_path / "base_athle").mkdir()
    (tmp_path / "inputs.hash").write_text("drive1")
    (tmp_path / "base_athle" / ".hash").write_text("base1")
    sortie = tmp_path / "out.txt"
    monkeypatch.setenv("GITHUB_OUTPUT", str(sortie))
    monkeypatch.delenv("PAGE_URL", raising=False)
    cc.main(str(tmp_path))
    assert (tmp_path / "inputs.hash").read_text() == cc.empreinte_combinee("drive1", "base1")
    assert sortie.read_text() == "changed=true\n"
