#!/usr/bin/env python3
"""Décide s'il faut reconstruire la page : compare l'empreinte des entrées à celle de la page en ligne.

Empreinte = empreinte des fichiers du Drive (data/inputs.hash, écrite par fetch_drive.py)
           + empreinte des CSV athle.fr (data/base_athle/.hash, écrite par fetch_base_athle.py).
Écrit data/inputs.hash (empreinte combinée, injectée dans la page) et, sous GitHub Actions, « changed=true|false ».
Sans PAGE_URL (push, lancement manuel), on reconstruit toujours.
"""

import hashlib
import os
import re
import sys
import urllib.request


def lire(chemin):
    try:
        return open(chemin).read().strip()
    except OSError:
        return ""


def empreinte_combinee(drive, base):
    return hashlib.sha256(f"{drive}|{base}".encode()).hexdigest()[:16]


def page_a_change(url, digest, lire_page=None):
    """True si la page en ligne n'a pas été construite avec exactement ces entrées."""
    if not url:
        return True
    try:
        t = (lire_page or (lambda u: urllib.request.urlopen(u, timeout=30).read().decode("utf-8", "replace")))(url)
    except Exception as e:
        print("page en ligne illisible, on reconstruit :", e)
        return True
    m = re.search(r'<meta name="acl-build" content="[^"]*inputs=([0-9a-f]+)', t)
    return not (m and m.group(1) == digest)


def main(data="data"):
    digest = empreinte_combinee(lire(f"{data}/inputs.hash"), lire(f"{data}/base_athle/.hash"))
    open(f"{data}/inputs.hash", "w").write(digest)
    changed = page_a_change(os.environ.get("PAGE_URL"), digest)
    print(f"empreinte {digest} ; changed = {changed}")
    if os.environ.get("GITHUB_OUTPUT"):
        open(os.environ["GITHUB_OUTPUT"], "a").write(f"changed={str(changed).lower()}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
