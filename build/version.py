"""Version du site affichée dans les pages : fichier `VERSION` à la racine du dépôt (ex. `0.2.0`).

Publier une version = changer `VERSION` (et `version` de pyproject.toml), commiter, puis poser le tag `v` + ce numéro (`v0.2.0`).
Le workflow GitHub refuse un tag qui ne correspond pas au fichier VERSION du même commit.

  python build/version.py                 affiche la version et l'état des tags (contrôle en local)
  python build/version.py --verifier v0.2.0   code retour 1 si le tag ne correspond pas à VERSION

Ordre de résolution pour les pages : variable SITE_VERSION (forçage ponctuel), puis fichier VERSION, sinon « dev ».
"""

import os
import re
import subprocess
import sys

RACINE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
FICHIER = os.path.join(RACINE, "VERSION")


def lire_fichier(chemin=FICHIER):
    try:
        v = open(chemin, encoding="utf-8").read().strip()
    except OSError:
        return ""
    return v if re.fullmatch(r"\d+\.\d+\.\d+([-+.][0-9A-Za-z.]+)?", v) else ""


def version_du_site(env=None, chemin=FICHIER):
    env = os.environ if env is None else env
    v = (env.get("SITE_VERSION") or "").strip()
    if v:
        return v
    f = lire_fichier(chemin)
    return f"v{f}" if f else "dev"


def _git(*args):
    try:
        r = subprocess.run(["git", *args], cwd=RACINE, capture_output=True, text=True, timeout=10, check=True)
        return r.stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return ""


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    f = lire_fichier()
    if argv[:1] == ["--verifier"]:
        tag = argv[1] if len(argv) > 1 else ""
        if not f or tag.lstrip("v") != f:
            print(f"Le tag « {tag} » ne correspond pas au fichier VERSION ({f or 'absent ou invalide'}). Mettre VERSION (et pyproject.toml) à jour avant de taguer.")
            return 1
        print(f"Tag {tag} conforme à VERSION.")
        return 0
    dernier = _git("tag", "--list", "v[0-9]*", "--sort=-v:refname").splitlines()[:1]
    existe = bool(_git("tag", "--list", f"v{f}"))
    print(f"Version du site (fichier VERSION) : {f or 'absente ou invalide'}")
    print(f"Dernier tag git : {dernier[0] if dernier else 'aucun'}")
    if f:
        print(f"Le tag v{f} existe : {'oui' if existe else 'non (pas encore publiée)'}")
        if existe and _git("rev-list", "-n1", f"v{f}") != _git("rev-parse", "HEAD"):
            print("Attention : HEAD est différent du commit taggué (modifications non publiées).")
    return 0 if f else 1


if __name__ == "__main__":
    sys.exit(main())
