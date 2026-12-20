#!/usr/bin/env python3
"""Chaîne complète : BRONZE → SILVER → GOLD → site. La même commande en local et sous GitHub Actions.

  BRONZE  Drive (SI-FFA officiel, records, saisies manuelles, exclusions) + athle.fr (4 dernières semaines, 4 clubs)
  SILVER  fusion des deux, sans doublons (SI-FFA prioritaire), avec LICENCE (club) et PROVENANCE
  GOLD    records du club
  SITE    index.html, stade.html, horsstade.html, records.html + data.js

Local (rien n'est écrit dans le Drive ; tout est dans out/ et site/) :
    uv run python build/pipeline.py
    uv run python build/pipeline.py --skip-drive --skip-athle      # rejouer sans rien retélécharger (itérer sur le site)
GitHub Actions (--mode github) : en plus, dépose les classeurs athle.fr dans PERFORMANCES_BASE_ATHLE,
le silver et le gold dans APP_ACL_PERFORMANCES.

Réglages : variables d'environnement ou fichier .env (voir .env.example).
"""

import argparse
import datetime
import glob
import hashlib
import os
import sys

import acl_settings
import bronze
import build_site
import check_changed
import memoire_records
import drive_io
import silver
import version
from athletics_performance import Diagnostics
from athletics_performance.siffa import read_siffa_exports

SILVER = "silver/SILVER_performances.csv"
GOLD = "gold/GOLD_records_club_latest.xlsx"
MEMOIRE = "gold/GOLD_records_club_ACL.csv"


def construire_silver(out, diag):
    """Lit les deux bronzes, écrit out/silver/SILVER_performances.csv."""
    print("SILVER : fusion SI-FFA / athle.fr")
    siffa = read_siffa_exports(os.path.join(out, "bronze", "siffa"), diag, acl_settings.ACL_SECTIONS)
    csv_base = bronze.classeurs_en_csv(out, os.path.join(out, "tmp", "base_athle_csv"))
    base = read_siffa_exports(csv_base, diag, acl_settings.ACL_SECTIONS) if bronze.classeurs_base(out) else []
    rapport = []
    rows, stats = silver.construire(siffa, base, diag, rapport)
    bronze.ecrire_diagnostic(rapport, os.path.join(out, "diagnostic", "fusion_base_athle.csv"))
    print("     diagnostic ligne par ligne : out/diagnostic/fusion_base_athle.csv (données personnelles : ne pas partager)")
    silver.ecrire(rows, os.path.join(out, SILVER))
    print(f"     {len(rows)} lignes : " + ", ".join(f"{k} {v}" for k, v in silver.resume(rows).items()))
    return stats


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--mode", choices=["local", "github"], default="local")
    ap.add_argument("--out", default="out", help="dossier de travail (non versionné)")
    ap.add_argument("--site", default="site", help="dossier des pages générées")
    ap.add_argument("--semaines", type=int, default=acl_settings.SEMAINES_BASE_ATHLE, help="semaines athle.fr relues")
    ap.add_argument("--skip-drive", action="store_true", help="ne pas retélécharger le Drive (réutilise out/bronze)")
    ap.add_argument("--skip-athle", action="store_true", help="ne pas relire athle.fr (réutilise out/bronze/base_athle)")
    ap.add_argument("--only-if-changed", action="store_true", help="ne rien faire si les entrées sont celles de la page en ligne (PAGE_URL)")
    ap.add_argument("--reseed-records", action="store_true", help="repartir du classeur de RECORDS_GESTION_AUTOMATIQUE au lieu de GOLD_records_club_ACL.csv")
    ap.add_argument("--force", action="store_true", help="écrire les pages malgré les contrôles en échec")
    ap.add_argument("--previous", help="page en ligne (URL) ou fichier index.html précédent, pour les contrôles")
    ap.add_argument("--maj-base-athle-drive", action="store_true", help="déposer dans PERFORMANCES_BASE_ATHLE les classeurs athle.fr qui viennent d'être lus (à lancer depuis un poste où athle.fr répond : le workflow GitHub s'en sert si athle.fr lui est bloqué)")
    ap.add_argument("--athle-seulement", action="store_true", help="relire athle.fr (4 clubs) et déposer les classeurs dans PERFORMANCES_BASE_ATHLE, sans rien construire (ni silver, ni site) : le workflow quotidien de GitHub les intègre au tableau de bord et aux records tant qu'ils ne sont pas dans SI-FFA")
    ap.add_argument("--site-version", help="version affichée sur le site (défaut : SITE_VERSION, sinon le dernier tag git)")
    a = ap.parse_args(argv)
    if a.athle_seulement:
        a.skip_drive, a.skip_athle, a.maj_base_athle_drive = True, False, True
    drive_io.charger_env()
    env = os.environ
    site_version = a.site_version or version.version_du_site(env)
    print(f"Version du site : {site_version}")
    diag = Diagnostics()
    github = a.mode == "github"
    s = None

    print("BRONZE")
    empreinte_drive = ""
    frais = set()
    if not a.skip_drive:
        s = drive_io.session(ecriture=github)
        empreinte_drive = bronze.telecharger_drive(s, env, a.out, reseed=a.reseed_records)
        print(f"  Drive : {len(os.listdir(os.path.join(a.out, 'bronze', 'siffa')))} CSV SI-FFA, classeur des records, saisies manuelles")
    if not a.skip_athle:
        comptes = bronze.lire_base_athle(a.out, a.semaines, diag=diag)
        print("  athle.fr : " + ", ".join(f"{k} {'échec' if v < 0 else v}" for k, v in comptes.items()))
        echecs = [k for k, v in comptes.items() if v < 0]
        frais = {k for k, v in comptes.items() if v >= 0}
        if echecs and env.get("GDRIVE_BASE_ATHLE_FOLDER_ID") and not a.athle_seulement and (github or a.maj_base_athle_drive or not a.skip_drive):
            s = s or drive_io.session(ecriture=github)
            reprises = bronze.recuperer_copies_drive(s, env["GDRIVE_BASE_ATHLE_FOLDER_ID"], a.out, echecs)
            for k, jour in reprises.items():
                age = (datetime.date.today() - datetime.date.fromisoformat(jour)).days if jour else 99
                print(f"  athle.fr illisible pour {k} : dernière copie du Drive reprise ({jour}, {age} jour(s))")
                if github:
                    print(f"::warning::athle.fr inaccessible depuis GitHub pour {k} : copie du Drive du {jour} utilisée" + (" (ANCIENNE : relancer pipeline.py --maj-base-athle-drive depuis un poste local)" if age > 3 else ""))
            echecs = [k for k in echecs if k not in reprises]
        if echecs and env.get("GITHUB_ACTIONS"):
            print(f"::warning::athle.fr illisible et aucune copie du Drive pour {', '.join(echecs)} : les lignes de ces clubs ne sont pas complétées")
        if a.maj_base_athle_drive:
            s_ecr = drive_io.session(ecriture=True)
            for chemin in bronze.classeurs_base(a.out):
                if os.path.basename(chemin) in {bronze.nom_classeur_base(k) for k in frais}:
                    drive_io.deposer(s_ecr, _exige(env, "GDRIVE_BASE_ATHLE_FOLDER_ID"), chemin)
            print(f"  classeurs athle.fr ({', '.join(sorted(frais)) or 'aucun'}) déposés dans PERFORMANCES_BASE_ATHLE")
        if a.athle_seulement:
            if echecs:
                print(f"athle.fr illisible pour {', '.join(echecs)} : rien déposé pour ces clubs (la copie du Drive reste celle du dernier dépôt réussi).")
                return 1
            print("Terminé : le prochain passage du workflow GitHub (ou « Run workflow ») intègre ces données.")
            return 0
    empreinte = hashlib.sha256(f"{empreinte_drive}|{bronze.empreinte_dossier(os.path.join(a.out, 'bronze', 'base_athle'))}|{site_version}".encode()).hexdigest()[:16]      # un nouveau tag change l'empreinte : la page est republiée

    if a.only_if_changed and not check_changed.page_a_change(env.get("PAGE_URL"), empreinte):
        print("Entrées identiques à la page en ligne : rien à faire.")
        _sortie("changed", "false")
        return 0

    construire_silver(a.out, diag)
    records = sorted(glob.glob(os.path.join(a.out, "bronze", "records", "acl_records_club_*.xlsx")))
    if not records:
        raise SystemExit("classeur des records absent de out/bronze/records (lancer sans --skip-drive)")
    man, excl = (os.path.join(a.out, "bronze", "manuel", n) for n in (bronze.MAN, bronze.EXCL))
    ajout = memoire_records.completer_colonnes(records[-1])      # idempotent : aussi avec --skip-drive
    if ajout:
        print(f"  classeur des records : colonne(s) ajoutée(s) dans la copie locale : {', '.join(ajout)}")
    args = ["--silver", os.path.join(a.out, SILVER), "--records", records[-1], "--site", a.site,
            "--gold", os.path.join(a.out, GOLD), "--rapport", os.path.join(a.out, "gold", "rapport_records.csv"),
            "--inputs-hash", empreinte, "--site-version", site_version, "--memoire", os.path.join(a.out, MEMOIRE)]
    if os.path.isfile(man): args += ["--manuel", man]
    if os.path.isfile(excl): args += ["--exclusions", excl]
    if a.previous: args += ["--previous", a.previous]
    if a.force: args.append("--force")
    code = build_site.main(args)
    if code:
        return code

    if github:
        print("DRIVE : dépôt des couches")
        s = s or drive_io.session(ecriture=True)
        for chemin in bronze.classeurs_base(a.out):
            if os.path.basename(chemin) in {bronze.nom_classeur_base(k) for k in frais}:      # pas de redépôt d'une copie reprise du Drive (elle paraîtrait récente)
                drive_io.deposer(s, _exige(env, "GDRIVE_BASE_ATHLE_FOLDER_ID"), chemin)
        for chemin in (os.path.join(a.out, SILVER), os.path.join(a.out, GOLD), os.path.join(a.out, MEMOIRE)):
            drive_io.deposer(s, _exige(env, "GDRIVE_APP_FOLDER_ID"), chemin)
        # point de contrôle daté de la mémoire des records (repartir d'un ancien état : le recopier sous le nom GOLD_records_club_ACL.csv dans APP_ACL_PERFORMANCES)
        drive_io.deposer(s, _exige(env, "GDRIVE_RECORDS_FOLDER_ID"), os.path.join(a.out, MEMOIRE), nom=f"records_club_ACL_{datetime.date.today():%Y%m%d}.csv")
        d_pdf = os.path.join(a.site, "pdf")
        for f in sorted(os.listdir(d_pdf)) if os.path.isdir(d_pdf) else []:
            drive_io.deposer(s, _exige(env, "GDRIVE_RECORDS_FOLDER_ID"), os.path.join(d_pdf, f))
        print("  classeurs athle.fr → PERFORMANCES_BASE_ATHLE ; silver, gold et mémoire des records → APP_ACL_PERFORMANCES ; PDF et point de contrôle records_club_ACL_AAAAMMJJ.csv → RECORDS_GESTION_AUTOMATIQUE")
    _sortie("changed", "true")
    print(f"\nTerminé. Ouvrir {os.path.join(a.site, 'index.html')} dans un navigateur.")
    return 0


def _exige(env, nom):
    if not env.get(nom):
        raise SystemExit(f"{nom} absent (voir .env.example)")
    return env[nom]


def _sortie(cle, valeur):
    if os.environ.get("GITHUB_OUTPUT"):
        open(os.environ["GITHUB_OUTPUT"], "a").write(f"{cle}={valeur}\n")


if __name__ == "__main__":
    sys.exit(main())
