#!/usr/bin/env python3
"""Télécharge depuis Google Drive (Drive partagé compris) les fichiers d'entrée du site :
  *.csv                              exports SI-FFA (un par club et par saison), dossier PERFORMANCES_SIFFA
  acl_records_club_latest.xlsx       classeur des records recalculé (dossier RECORDS_GESTION_AUTOMATIQUE) ;
  acl_records_club_AAAAMMJJ.xlsx     à défaut, le plus récent des classeurs datés (anciens noms records_club_ACL_*
                                     acceptés ; un Google Sheet est exporté en xlsx)
  performances_manuelles.csv         performances saisies à la main, individuelles et relais (facultatif)
  exclusions_licences.txt            licences à anonymiser / supprimer (facultatif)
Variables d'environnement :
  GDRIVE_SA_KEY                      JSON du compte de service
  GDRIVE_SIFFA_FOLDER_ID             dossier des exports SI-FFA (parcouru récursivement)
  GDRIVE_RECORDS_FOLDER_ID           dossier du classeur des records
  GDRIVE_MANUAL_FOLDER_ID            facultatif : dossier de performances_manuelles.csv et exclusions_licences.txt
                                     (à défaut : dossiers des records puis des exports)
  GDRIVE_FOLDER_ID                   ancien réglage à dossier unique, encore accepté pour les deux rôles
Écrit data/ et data/inputs.hash ; la décision « reconstruire ou non » est prise ensuite par check_changed.py.
Compte de service : lecture seule, à ajouter comme lecteur de chaque dossier.
"""
import hashlib, json, os, re, sys
import google.auth.transport.requests as gtr
from google.oauth2 import service_account

API = 'https://www.googleapis.com/drive/v3'
XLSX = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'

FOLDER = 'application/vnd.google-apps.folder'
RECORDS_RE = re.compile(r'^(acl_records_club|records_club_ACL)', re.I)
MAN = 'performances_manuelles.csv'
EXCL = 'exclusions_licences.txt'

def list_files(s, root):
    """Tous les fichiers d'un dossier et de ses sous-dossiers (parcours récursif)."""
    files, todo, vus = [], [root], set()
    while todo:
        cur = todo.pop()
        if cur in vus: continue
        vus.add(cur); tok = None
        while True:
            p = {'q': f"'{cur}' in parents and trashed=false", 'pageSize': 200, 'supportsAllDrives': 'true', 'includeItemsFromAllDrives': 'true',
                 'fields': 'nextPageToken,files(id,name,mimeType,modifiedTime,md5Checksum,size)'}
            if tok: p['pageToken'] = tok
            r = s.get(f'{API}/files', params=p); r.raise_for_status(); j = r.json()
            for f in j['files']:
                if f['mimeType'] == FOLDER: todo.append(f['id'])
                else: files.append(f)
            tok = j.get('nextPageToken')
            if not tok: break
    return files

def choisir_records(files):
    """acl_records_club_latest.xlsx s'il existe ; sinon le classeur daté (ou ancien nom) le plus récent."""
    def est_xlsx(f): return f['name'].lower().endswith('.xlsx') or f['mimeType'] == 'application/vnd.google-apps.spreadsheet'
    cands = [f for f in files if RECORDS_RE.match(f['name']) and est_xlsx(f)]
    latest = [f for f in cands if re.match(r'acl_records_club_latest', f['name'], re.I)]
    if latest: return max(latest, key=lambda f: f['modifiedTime'])
    def cle(f):
        m = re.search(r'(\d{8})', f['name'])
        return (m.group(1) if m else '', f['modifiedTime'])
    return max(cands, key=cle) if cands else None

def main(out='data'):
    if not os.environ.get('GDRIVE_SA_KEY'): sys.exit('Secret GDRIVE_SA_KEY absent : voir la section « Mise en place » du README')
    unique = os.environ.get('GDRIVE_FOLDER_ID')
    siffa = os.environ.get('GDRIVE_SIFFA_FOLDER_ID') or unique
    recs = os.environ.get('GDRIVE_RECORDS_FOLDER_ID') or unique
    manuel = os.environ.get('GDRIVE_MANUAL_FOLDER_ID')
    if not siffa or not recs: sys.exit('Secrets GDRIVE_SIFFA_FOLDER_ID et GDRIVE_RECORDS_FOLDER_ID absents (ou GDRIVE_FOLDER_ID) : voir le README')
    info = json.loads(os.environ['GDRIVE_SA_KEY'])
    cred = service_account.Credentials.from_service_account_info(info, scopes=['https://www.googleapis.com/auth/drive.readonly'])
    s = gtr.AuthorizedSession(cred)
    f_siffa = list_files(s, siffa)
    f_recs = f_siffa if recs == siffa else list_files(s, recs)
    f_man = list_files(s, manuel) if manuel else []
    csvs = [f for f in f_siffa if f['name'].lower().endswith('.csv') and f['name'].lower() != MAN]
    rec = choisir_records(f_recs)
    # saisies manuelles et exclusions : dossier dédié, sinon dossier des records, sinon dossier des exports
    chercher = lambda nom: next((f for f in f_man + f_recs + f_siffa if f['name'].lower() == nom), None)
    man = [chercher(MAN)] if chercher(MAN) else []
    ex = [chercher(EXCL)] if chercher(EXCL) else []
    if not csvs: sys.exit('Aucun CSV dans le dossier Drive des exports SI-FFA')
    if not rec: sys.exit('Aucun classeur acl_records_club_* dans le dossier Drive des records')
    os.makedirs(f'{out}/perfs', exist_ok=True)
    def get(f, dest, export=False):
        url = f"{API}/files/{f['id']}" + ('/export' if export else '')
        r = s.get(url, params=({'mimeType': XLSX} if export else {'alt': 'media', 'supportsAllDrives': 'true'})); r.raise_for_status()
        open(dest, 'wb').write(r.content)
    h = hashlib.sha256()
    for f in sorted(csvs, key=lambda f: f['name']):
        get(f, f"{out}/perfs/{f['name']}"); h.update(f"{f['name']}|{f.get('md5Checksum') or f['modifiedTime']}".encode())
    get(rec, f'{out}/acl_records_club.xlsx', export=rec['mimeType'] == 'application/vnd.google-apps.spreadsheet')
    # nom daté pour la date du classeur affichée dans la page : AAAAMMJJ du nom, sinon date de modification (cas de « latest »)
    m = re.search(r'(\d{8})', rec['name']); stamp = m.group(1) if m else rec['modifiedTime'][:10].replace('-', '')
    os.replace(f'{out}/acl_records_club.xlsx', f'{out}/acl_records_club_{stamp}.xlsx')
    h.update(f"{rec['name']}|{rec.get('md5Checksum') or rec['modifiedTime']}".encode())
    if man:
        get(man[0], f'{out}/performances_manuelles.csv'); h.update(f"man|{man[0].get('md5Checksum') or man[0]['modifiedTime']}".encode())
    if ex:
        get(ex[0], f'{out}/exclusions_licences.txt'); h.update(f"excl|{ex[0].get('md5Checksum') or ex[0]['modifiedTime']}".encode())
    digest = h.hexdigest()[:16]
    open(f'{out}/inputs.hash', 'w').write(digest)
    print(f'{len(csvs)} CSV, classeur « {rec["name"]} », saisies manuelles : {"oui" if man else "non"}, exclusions : {"oui" if ex else "non"} ; empreinte {digest}')

if __name__ == '__main__':
    main()
