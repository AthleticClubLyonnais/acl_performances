"""Version du site : fichier VERSION, forçage par SITE_VERSION, contrôle du tag."""

import os
import re

import version


def test_fichier_version_est_celui_de_pyproject():
    pyproject = open(os.path.join(version.RACINE, "pyproject.toml"), encoding="utf-8").read()
    assert re.search(r'^version = "%s"$' % re.escape(version.lire_fichier()), pyproject, re.M)


def test_resolution(tmp_path):
    f = tmp_path / "VERSION"
    f.write_text("1.2.3\n", encoding="utf-8")
    assert version.version_du_site({}, chemin=str(f)) == "v1.2.3"
    assert version.version_du_site({"SITE_VERSION": " v9.9.9 "}, chemin=str(f)) == "v9.9.9"      # forçage
    f.write_text("pas une version", encoding="utf-8")
    assert version.version_du_site({}, chemin=str(f)) == "dev"
    assert version.version_du_site({}, chemin=str(tmp_path / "absent")) == "dev"


def test_verifier_tag(capsys):
    v = version.lire_fichier()
    assert version.main(["--verifier", f"v{v}"]) == 0
    assert version.main(["--verifier", "v99.0.0"]) == 1
