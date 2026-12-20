#!/usr/bin/env python3
"""Lit sur athle.fr (base « résultats ») les dernières semaines des clubs de l'ACL.

Les exports SI-FFA sont téléchargés à la main : les résultats des derniers jours en sont absents.
Ce script lit la base publique athle.fr pour les quatre clubs (voir acl_settings.CLUBS) et écrit un CSV
au format SI-FFA par club dans data/base_athle/. `build_site.py --base` les fusionne ensuite avec
les exports, SI-FFA étant prioritaire.

Un échec (site indisponible, accès refusé aux serveurs GitHub…) n'arrête rien : la page est
alors construite avec les seuls exports SI-FFA, et un avertissement est écrit dans le journal.

Usage : python build/fetch_base_athle.py [--semaines 3] [--out data/base_athle]
"""

import argparse
import datetime
import hashlib
import os
import sys

from athletics_performance import Diagnostics, fetch_base_athle, write_siffa_csv

import acl_settings


def lire_clubs(out, since, until, fetcher=None, pause=1.0, diag=None, clubs=acl_settings.CLUBS):
    """Écrit un CSV par club ; renvoie {étiquette: nombre de lignes, -1 si échec}."""
    diag = diag or Diagnostics()
    os.makedirs(out, exist_ok=True)
    for ancien in os.listdir(out):                       # repartir d'un dossier propre
        if ancien.startswith("base_athle_") and ancien.endswith(".csv"):
            os.remove(os.path.join(out, ancien))
    comptes = {}
    for numero, etiquette in clubs:
        try:
            hist = fetch_base_athle(numero, since, until, fetcher=fetcher, pause=pause, diagnostics=diag)
        except Exception as e:                           # réseau, blocage, page inattendue
            diag.warn(f"base athle.fr {etiquette} ({numero}) illisible : {type(e).__name__} : {e}")
            comptes[etiquette] = -1
            continue
        if hist.unreadable:
            diag.warn(f"base athle.fr {etiquette} : {hist.unreadable} ligne(s) illisible(s)")
        comptes[etiquette] = len(hist.results)
        if hist.results:
            chemin = os.path.join(out, f"base_athle_{etiquette}_{numero}.csv")
            write_siffa_csv(hist.results, chemin, club_id=numero, origin=etiquette)
    return comptes


def empreinte(out):
    """Empreinte du contenu des CSV (change dès qu'un résultat apparaît ou est corrigé)."""
    h = hashlib.sha256()
    if os.path.isdir(out):
        for nom in sorted(os.listdir(out)):
            if nom.endswith(".csv"):
                h.update(nom.encode())
                h.update(open(os.path.join(out, nom), "rb").read())
    return h.hexdigest()[:16]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--semaines", type=int, default=acl_settings.SEMAINES_BASE_ATHLE)
    ap.add_argument("--out", default="data/base_athle")
    ap.add_argument("--pause", type=float, default=1.0, help="secondes entre deux pages (ménager le site)")
    a = ap.parse_args(argv)
    diag = Diagnostics()
    until = datetime.date.today()
    since = until - datetime.timedelta(weeks=a.semaines)
    print(f"base athle.fr : du {since:%d/%m/%Y} au {until:%d/%m/%Y}")
    comptes = lire_clubs(a.out, since, until, pause=a.pause, diag=diag)
    print("  " + ", ".join(f"{k} : {'échec' if v < 0 else v}" for k, v in comptes.items()))
    echecs = [k for k, v in comptes.items() if v < 0]
    if echecs and os.environ.get("GITHUB_ACTIONS"):
        print(f"::warning::base athle.fr illisible pour {', '.join(echecs)} : page construite avec SI-FFA seul pour ces clubs")
    os.makedirs(a.out, exist_ok=True)
    with open(os.path.join(a.out, ".hash"), "w") as f:
        f.write(empreinte(a.out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
