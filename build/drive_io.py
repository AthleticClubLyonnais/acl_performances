"""Accès Google Drive : lister, télécharger, déposer.

Identifiants, dans cet ordre :
  1. compte Google autorisé une fois avec rclone (le même montage que l'appli road-to) : RCLONE_CLIENT_ID, RCLONE_CLIENT_SECRET,
     RCLONE_TOKEN (le JSON « token = … » de `rclone config show gdrive`) ;
  2. compte de service : GDRIVE_SA_KEY (contenu JSON) ou GDRIVE_SA_KEY_FILE (chemin du fichier JSON).
En local, ces variables se mettent dans `.env` (ignoré par git, voir .env.example).
"""

import json
import os
import uuid

API = "https://www.googleapis.com/drive/v3"
UPLOAD = "https://www.googleapis.com/upload/drive/v3"
FOLDER = "application/vnd.google-apps.folder"
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
CSV = "text/csv"


def charger_env(chemin=".env"):
    """Lit un fichier .env (CLE=valeur) sans écraser les variables déjà définies."""
    if not os.path.isfile(chemin):
        return
    for ligne in open(chemin, encoding="utf-8"):
        ligne = ligne.strip()
        if not ligne or ligne.startswith("#") or "=" not in ligne:
            continue
        cle, _, val = ligne.partition("=")
        val = val.strip()
        if val[:1] in "\"'":                       # valeur entre guillemets : on garde tout ce qui est dedans
            fin = val.find(val[0], 1)
            val = val[1:fin] if fin > 0 else val[1:]
        elif " #" in val or val.startswith("#"):    # commentaire en fin de ligne
            val = val.split(" #")[0] if not val.startswith("#") else ""
        os.environ.setdefault(cle.strip(), val.strip())


def session(ecriture=False):
    """Session authentifiée. `ecriture=True` demande le droit d'écrire (le compte doit être éditeur des dossiers visés)."""
    import google.auth.transport.requests as gtr
    from google.oauth2 import service_account

    env = os.environ
    if env.get("RCLONE_TOKEN") and env.get("RCLONE_CLIENT_ID") and env.get("RCLONE_CLIENT_SECRET"):
        from google.oauth2.credentials import Credentials

        brut = env["RCLONE_TOKEN"].strip()
        try:
            jeton, _ = json.JSONDecoder().raw_decode(brut[brut.index("{"):])      # ignore tout texte après le JSON
        except (ValueError, KeyError):
            raise SystemExit("RCLONE_TOKEN illisible : il faut le JSON complet de « token = {…} » (rclone config show gdrive), sur une seule ligne, de { à }") from None
        if "refresh_token" not in jeton:
            raise SystemExit("RCLONE_TOKEN ne contient pas de refresh_token : refaire l'autorisation avec rclone config")
        cred = Credentials(token=None, refresh_token=jeton["refresh_token"], client_id=env["RCLONE_CLIENT_ID"], client_secret=env["RCLONE_CLIENT_SECRET"],
                           token_uri="https://oauth2.googleapis.com/token")
        return gtr.AuthorizedSession(cred)

    brut = os.environ.get("GDRIVE_SA_KEY")
    if not brut and os.environ.get("GDRIVE_SA_KEY_FILE"):
        brut = open(os.path.expanduser(os.environ["GDRIVE_SA_KEY_FILE"]), encoding="utf-8").read()
    if not brut:
        raise SystemExit("Identifiants Google absents : définir RCLONE_CLIENT_ID / RCLONE_CLIENT_SECRET / RCLONE_TOKEN, ou GDRIVE_SA_KEY / GDRIVE_SA_KEY_FILE (voir README, section « Mise en place »)")
    scope = "https://www.googleapis.com/auth/drive" if ecriture else "https://www.googleapis.com/auth/drive.readonly"
    cred = service_account.Credentials.from_service_account_info(json.loads(brut), scopes=[scope])
    return gtr.AuthorizedSession(cred)


def lister(s, racine):
    """Tous les fichiers d'un dossier et de ses sous-dossiers."""
    fichiers, a_voir, vus = [], [racine], set()
    while a_voir:
        cur = a_voir.pop()
        if cur in vus:
            continue
        vus.add(cur)
        tok = None
        while True:
            p = {"q": f"'{cur}' in parents and trashed=false", "pageSize": 200, "supportsAllDrives": "true", "includeItemsFromAllDrives": "true",
                 "fields": "nextPageToken,files(id,name,mimeType,modifiedTime,md5Checksum,size)"}
            if tok:
                p["pageToken"] = tok
            r = s.get(f"{API}/files", params=p)
            r.raise_for_status()
            j = r.json()
            for f in j["files"]:
                (a_voir.append(f["id"]) if f["mimeType"] == FOLDER else fichiers.append(f))
            tok = j.get("nextPageToken")
            if not tok:
                break
    return fichiers


def telecharger(s, f, dest, export=False):
    url = f"{API}/files/{f['id']}" + ("/export" if export else "")
    r = s.get(url, params=({"mimeType": XLSX} if export else {"alt": "media", "supportsAllDrives": "true"}))
    r.raise_for_status()
    os.makedirs(os.path.dirname(os.path.abspath(dest)), exist_ok=True)
    with open(dest, "wb") as fh:
        fh.write(r.content)


def deposer(s, dossier_id, chemin, nom=None, mime=None):
    """Dépose un fichier dans un dossier Drive ; remplace le contenu s'il existe déjà sous ce nom (même fichier, nouvelle version)."""
    nom = nom or os.path.basename(chemin)
    mime = mime or (XLSX if nom.endswith(".xlsx") else CSV if nom.endswith(".csv") else "application/pdf" if nom.endswith(".pdf") else "application/octet-stream")
    contenu = open(chemin, "rb").read()
    q = f"name='{nom}' and '{dossier_id}' in parents and trashed=false"
    r = s.get(f"{API}/files", params={"q": q, "supportsAllDrives": "true", "includeItemsFromAllDrives": "true", "fields": "files(id)"})
    r.raise_for_status()
    existants = r.json()["files"]
    if existants:
        r = s.patch(f"{UPLOAD}/files/{existants[0]['id']}", params={"uploadType": "media", "supportsAllDrives": "true"}, data=contenu, headers={"Content-Type": mime})
    else:
        b = uuid.uuid4().hex
        meta = json.dumps({"name": nom, "parents": [dossier_id]})
        corps = (f"--{b}\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n{meta}\r\n--{b}\r\nContent-Type: {mime}\r\n\r\n").encode() + contenu + f"\r\n--{b}--".encode()
        r = s.post(f"{UPLOAD}/files", params={"uploadType": "multipart", "supportsAllDrives": "true"}, data=corps, headers={"Content-Type": f"multipart/related; boundary={b}"})
    r.raise_for_status()
    return r.json().get("id")
