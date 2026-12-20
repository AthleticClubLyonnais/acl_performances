"""Couche BRONZE : données brutes, jamais modifiées.

  SI-FFA     exports officiels du Drive (PERFORMANCES_SIFFA), copiés tels quels dans out/bronze/siffa/
  BASE ATHLE dernières semaines lues sur athle.fr, un classeur xlsx par club (76 colonnes SI-FFA, sans LICENCE),
             out/bronze/base_athle/<Club>_performances_base_athle_latest.xlsx ; en mode github, copiés dans le Drive
  RECORDS    classeur des records, saisies manuelles et exclusions (Drive), copiés dans out/bronze/
"""

import datetime
import time
import hashlib
import os
import re
import shutil

import acl_settings
import drive_io
import memoire_records
import csv

from athletics_performance import Diagnostics, fetch_base_athle
from athletics_performance.baseathle import http_fetcher, parse_base_athle_line, parse_base_athle_page
from athletics_performance.siffa import SIFFA_COLUMNS, SIFFA_NCOL

RECORDS_RE = re.compile(r"^(acl_records_club|records_club_ACL)", re.I)
MAN, EXCL = "performances_manuelles.csv", "exclusions_licences.txt"
MEMOIRE = "GOLD_records_club_ACL.csv"


def nom_classeur_base(etiquette):
    return f"{acl_settings.NOMS_FICHIERS[etiquette]}_performances_base_athle_latest.xlsx"


def _vide(dossier, suffixes):
    os.makedirs(dossier, exist_ok=True)
    for f in os.listdir(dossier):
        if f.lower().endswith(suffixes):
            os.remove(os.path.join(dossier, f))


def choisir_records(fichiers):
    """acl_records_club_latest.xlsx s'il existe ; sinon le classeur daté (ou ancien nom) le plus récent."""
    est_xlsx = lambda f: f["name"].lower().endswith(".xlsx") or f["mimeType"] == "application/vnd.google-apps.spreadsheet"  # noqa: E731
    cands = [f for f in fichiers if RECORDS_RE.match(f["name"]) and est_xlsx(f)]
    latest = [f for f in cands if re.match(r"acl_records_club_latest", f["name"], re.I)]
    if latest:
        return max(latest, key=lambda f: f["modifiedTime"])

    def cle(f):
        m = re.search(r"(\d{8})", f["name"])
        return (m.group(1) if m else "", f["modifiedTime"])

    return max(cands, key=cle) if cands else None


def empreinte_dossier(dossier, suffixes=(".csv", ".xlsx")):
    h = hashlib.sha256()
    if os.path.isdir(dossier):
        for nom in sorted(os.listdir(dossier)):
            if nom.lower().endswith(suffixes):
                h.update(nom.encode())
                h.update(open(os.path.join(dossier, nom), "rb").read())
    return h.hexdigest()[:16]


# ───────────────────────── Drive → out/bronze ─────────────────────────
def telecharger_drive(s, env, out, reseed=False):
    """SI-FFA, records, saisies manuelles, exclusions. Renvoie l'empreinte des fichiers Drive."""
    siffa = env.get("GDRIVE_SIFFA_FOLDER_ID")
    recs = env.get("GDRIVE_RECORDS_FOLDER_ID")
    manuel = env.get("GDRIVE_MANUAL_FOLDER_ID")
    if not siffa:
        raise SystemExit("GDRIVE_SIFFA_FOLDER_ID est obligatoire (voir .env.example)")
    f_siffa, f_recs = drive_io.lister(s, siffa), (drive_io.lister(s, recs) if recs else [])
    f_man = drive_io.lister(s, manuel) if manuel else []
    h = hashlib.sha256()
    marque = lambda f: f.get("md5Checksum") or f["modifiedTime"]  # noqa: E731

    d = os.path.join(out, "bronze", "siffa")
    _vide(d, (".csv",))
    csvs = [f for f in f_siffa if f["name"].lower().endswith(".csv") and f["name"].lower() != MAN]
    if not csvs:
        raise SystemExit("Aucun CSV dans le dossier Drive des exports SI-FFA")
    pris = set()
    for f in sorted(csvs, key=lambda f: (f["name"], f["id"])):
        nom = f["name"] if f["name"] not in pris else f"{f['id'][:6]}_{f['name']}"
        pris.add(nom)
        drive_io.telecharger(s, f, os.path.join(d, nom))
        h.update(f"{nom}|{marque(f)}".encode())

    d = os.path.join(out, "bronze", "records")
    _vide(d, (".xlsx", ".csv"))
    memoire = None if reseed else next((f for f in (drive_io.lister(s, env["GDRIVE_APP_FOLDER_ID"]) if env.get("GDRIVE_APP_FOLDER_ID") else []) if f["name"] == MEMOIRE), None)
    if memoire:      # le pipeline relit ses propres records de la fois précédente
        drive_io.telecharger(s, memoire, os.path.join(d, MEMOIRE))
        stamp = memoire["modifiedTime"][:10].replace("-", "")
        memoire_records.csv_vers_classeur(os.path.join(d, MEMOIRE), os.path.join(d, f"acl_records_club_{stamp}.xlsx"))
        h.update(f"{MEMOIRE}|{marque(memoire)}".encode())
        print("  records : base = GOLD_records_club_ACL.csv (APP_ACL_PERFORMANCES)")
    else:
        if not recs:
            raise SystemExit("GDRIVE_RECORDS_FOLDER_ID est obligatoire au premier lancement (classeur des records de départ)")
        f_recs = drive_io.lister(s, recs)
        rec = choisir_records(f_recs)
        if not rec:
            raise SystemExit("Aucun classeur acl_records_club_* dans le dossier Drive des records")
        m = re.search(r"(\d{8})", rec["name"])
        stamp = m.group(1) if m else rec["modifiedTime"][:10].replace("-", "")
        drive_io.telecharger(s, rec, os.path.join(d, f"acl_records_club_{stamp}.xlsx"), export=rec["mimeType"] == "application/vnd.google-apps.spreadsheet")
        h.update(f"{rec['name']}|{marque(rec)}".encode())
        ajout = memoire_records.completer_colonnes(os.path.join(d, f"acl_records_club_{stamp}.xlsx"))
        if ajout:
            print(f"  classeur des records : colonne(s) ajoutée(s) dans la copie locale : {', '.join(ajout)}")
        print("  records : base = classeur de départ (RECORDS_GESTION_AUTOMATIQUE)")

    d = os.path.join(out, "bronze", "manuel")
    _vide(d, (".csv", ".txt"))
    chercher = lambda nom: next((f for f in f_man + f_recs + f_siffa if f["name"].lower() == nom), None)  # noqa: E731
    for nom in (MAN, EXCL):
        f = chercher(nom)
        if f:
            drive_io.telecharger(s, f, os.path.join(d, nom))
            h.update(f"{nom}|{marque(f)}".encode())
    return h.hexdigest()[:16]


# ───────────────────────── athle.fr → out/bronze/base_athle ─────────────────────────
def ecrire_classeur(lignes, chemin):
    """Classeur xlsx : en-tête SI-FFA (76 colonnes, sans LICENCE) puis les lignes, toutes en texte."""
    from openpyxl import Workbook

    wb = Workbook(write_only=True)
    ws = wb.create_sheet("performances")
    ws.append(list(SIFFA_COLUMNS))
    for r in lignes:
        ws.append([str(v) for v in r[:SIFFA_NCOL]])
    os.makedirs(os.path.dirname(os.path.abspath(chemin)), exist_ok=True)
    wb.save(chemin)


def avec_reprises(fetcher, essais=3, attente=10.0, diag=None, dormir=time.sleep):
    """Relance un accès réseau qui échoue de façon passagère (délai dépassé, coupure, HTTP 429 ou 5xx) : `essais` tentatives,
    avec une attente de attente, 2×attente… entre elles. Un refus explicite (403, 404…) n'est pas relancé."""
    def f(url):
        for n in range(1, essais + 1):
            try:
                return fetcher(url)
            except OSError as e:      # URLError, TimeoutError, ConnectionError ; HTTPError en est une sous-classe
                code = getattr(e, "code", None)
                passager = code is None or code == 429 or code >= 500
                if n == essais or not passager:
                    raise
                if diag:
                    diag.info(f"athle.fr : essai {n}/{essais} échoué ({type(e).__name__}), nouvel essai dans {attente * n:.0f} s")
                dormir(attente * n)
    return f


def lire_base_athle(out, semaines, fetcher=None, pause=1.0, diag=None, clubs=acl_settings.CLUBS, aujourdhui=None):
    """Un classeur par club (les 4 numéros FFA) ; renvoie {étiquette: nombre de lignes, -1 si échec}."""
    diag = diag or Diagnostics()
    d = os.path.join(out, "bronze", "base_athle")
    os.makedirs(d, exist_ok=True)
    fin = aujourdhui or datetime.date.today()
    debut = fin - datetime.timedelta(weeks=semaines)
    diag.info(f"base athle.fr : du {debut:%d/%m/%Y} au {fin:%d/%m/%Y}")
    comptes, illisibles = {}, []
    brut = fetcher or avec_reprises(http_fetcher(), diag=diag)
    for numero, etiquette in clubs:
        def tracer(url, _e=etiquette):
            html = brut(url)
            m = re.search(r"frmsaison=(\d{4})", url)
            for ligne in parse_base_athle_page(html).lines:
                if parse_base_athle_line(ligne, int(m.group(1)) if m else fin.year) is None:
                    illisibles.append({"club": _e, "page": url, "club_athle": ligne.club_label, "cellules": " | ".join(ligne.cells)})
            return html

        try:
            hist = fetch_base_athle(numero, debut, fin, fetcher=tracer, pause=pause, diagnostics=diag)
        except Exception as e:  # réseau, blocage, page inattendue
            diag.warn(f"base athle.fr {etiquette} ({numero}) illisible : {type(e).__name__} : {e}")
            comptes[etiquette] = -1
            continue
        if hist.unreadable:
            diag.warn(f"base athle.fr {etiquette} : {hist.unreadable} ligne(s) illisible(s)")
        if hist.unreadable and (not hist.results or hist.unreadable >= max(5, len(hist.results) + 1)):
            # page reçue (HTTP 200) mais en grande partie incompréhensible (page modifiée, page de blocage) : ni écriture ni dépôt
            diag.warn(f"base athle.fr {etiquette} : page reçue mais {hist.unreadable} ligne(s) sur {hist.unreadable + len(hist.results)} illisible(s) : lecture écartée")
            comptes[etiquette] = -1
            continue
        lignes = hist.to_siffa_rows(club_id=numero)
        ecrire_classeur(lignes, os.path.join(d, nom_classeur_base(etiquette)))
        comptes[etiquette] = len(lignes)
    if comptes and all(v == 0 for v in comptes.values()):
        # aucun résultat pour aucun des clubs en plusieurs semaines : page vide ou méconnaissable, pas une accalmie
        diag.warn("base athle.fr : aucun résultat pour aucun club (page vide ou méconnaissable) : lecture écartée")
        for etiquette in comptes:
            comptes[etiquette] = -1
            chemin = os.path.join(d, nom_classeur_base(etiquette))
            if os.path.exists(chemin):
                os.remove(chemin)
    ecrire_diagnostic(illisibles, os.path.join(out, "diagnostic", "lignes_illisibles_athle.csv"), ["club", "page", "club_athle", "cellules"])
    return comptes


def ecrire_diagnostic(lignes, chemin, colonnes=None):
    """CSV de contrôle (`;`, UTF-8) : une ligne par dict ; contient des données personnelles, reste dans out/ (non versionné)."""
    os.makedirs(os.path.dirname(os.path.abspath(chemin)), exist_ok=True)
    colonnes = colonnes or (list(lignes[0]) if lignes else ["vide"])
    with open(chemin, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=colonnes, delimiter=";", extrasaction="ignore")
        w.writeheader()
        w.writerows(lignes)


def classeurs_base(out):
    d = os.path.join(out, "bronze", "base_athle")
    return sorted(os.path.join(d, f) for f in os.listdir(d) if f.endswith(".xlsx")) if os.path.isdir(d) else []


def recuperer_copies_drive(s, dossier_id, out, etiquettes):
    """athle.fr illisible (ex. serveurs GitHub bloqués) : reprend la dernière copie déposée dans PERFORMANCES_BASE_ATHLE.

    Renvoie {étiquette: date de la copie (AAAA-MM-JJ)} pour les clubs dont une copie a été trouvée.
    """
    import drive_io

    fichiers = drive_io.lister(s, dossier_id)
    d = os.path.join(out, "bronze", "base_athle")
    os.makedirs(d, exist_ok=True)
    reprises = {}
    for e in etiquettes:
        nom = nom_classeur_base(e)
        candidats = sorted((f for f in fichiers if f["name"] == nom), key=lambda f: f.get("modifiedTime", ""))
        if candidats:
            drive_io.telecharger(s, candidats[-1], os.path.join(d, nom))
            reprises[e] = candidats[-1].get("modifiedTime", "")[:10]
    return reprises


def classeurs_en_csv(out, dest):
    """Convertit les classeurs athle.fr en CSV temporaires, lisibles par `read_siffa_exports`."""
    from openpyxl import load_workbook

    shutil.rmtree(dest, ignore_errors=True)
    os.makedirs(dest)
    for chemin in classeurs_base(out):
        ws = load_workbook(chemin, read_only=True).active
        with open(os.path.join(dest, os.path.basename(chemin)[:-5] + ".csv"), "w", encoding="utf-8", newline="") as f:
            for row in ws.iter_rows(values_only=True):
                f.write(";".join("" if v is None else str(v).replace(";", ",").replace("\n", " ") for v in row) + "\n")
    return dest
