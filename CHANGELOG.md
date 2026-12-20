# Changelog

Toutes les évolutions notables de l'application sont consignées ici.
Format inspiré de [Keep a Changelog](https://keepachangelog.com/fr/1.1.0/), versions selon [SemVer](https://semver.org/lang/fr/).

Le package [`athletics-performance`](https://github.com/AthleticClubLyonnais/athletics-performance) (logique métier) est versionné séparément ; cette version utilise la 0.3.0.

## [0.1.0] - 2026-12-20

Première version de l'application : le site est désormais généré par une chaîne reproductible (bronze, silver, gold) plutôt que par une page HTML copiée à la main.

### Ajouté

- **Chaîne bronze → silver → gold → site** (`build/pipeline.py`), identique en local (`--mode local`) et sous GitHub Actions (`--mode github`).
  - **Bronze** : exports SI-FFA lus sur le Drive, 4 dernières semaines d'athle.fr pour les clubs ACL, ACT, ACD et ACM, classeur des records, saisies manuelles et exclusions RGPD.
  - **Silver** (`SILVER_performances.csv`) : fusion sans doublons, colonnes `LICENCE` (club d'origine) et `PROVENANCE` (`SIFFA`, `BASE ATHLE`, `RECORD HISTORIQUE`).
  - **Gold** (`GOLD_records_club_latest.xlsx`) : records du club avec provenance.
- **Règle de l'étoile** : `*` signifie « pas encore confirmé par l'export SI-FFA ». SI-FFA est prioritaire sur athle.fr ; l'étoile disparaît dès que l'export suivant contient la ligne.
- **Mémoire des records** (`GOLD_records_club_ACL.csv`) : relue et mise à jour à chaque exécution, avec vérification contre SI-FFA (`RETROUVE SIFFA` / `NON RETROUVE`) ; `--reseed-records` pour repartir du classeur.
- **PDF des records** (Hommes, Femmes, Mixtes) et **point de contrôle daté** `records_club_ACL_AAAAMMJJ.csv`, déposés dans `RECORDS_GESTION_AUTOMATIQUE`.
- **Dépôts dans le Drive** en mode github : `APP_ACL_PERFORMANCES` (silver, gold, mémoire des records), `PERFORMANCES_BASE_ATHLE` (classeurs athle.fr), `RECORDS_GESTION_AUTOMATIQUE` (PDF et point de contrôle).
- **Site en plusieurs pages** partageant un même jeu de données (`data.js`) : résultats de la semaine, stade, hors stade (cross, route, trail), records ; anciens liens redirigés.
- **Records** : détection des relais battus, épreuves combinées, étiquette de club, version mobile, filtres par club et catégorie, rapport des records non vérifiés.
- **Panorama** des athlètes (régularité, cotation, niveaux) et saisie manuelle de performances et de relais.
- **Contrôles avant publication** (colonnes attendues, baisse de plus de 2 % des performances, recul de la dernière date…) et option `--force`.
- **Publication conditionnelle** : workflow quotidien `publier.yml`, qui ne republie que si les entrées (Drive, athle.fr) ont changé depuis la page en ligne ; lancement manuel possible.
- **CI** (`ci.yml`) : `ruff` et 47 tests sur données fictives.
- Projet géré avec `uv` (`pyproject.toml`, `uv.lock`) ; modèle `.env.example` ; `Taskfile.yml` pour les commandes courantes (`task`).

### Modifié

- Les pages ne sont plus commitées : elles sont générées et publiées par le workflow (`site/*.html`, `site/data.js` et `site/pdf/` ignorés par git).
- Les données restent hors du dépôt : le workflow les lit sur le Drive via les secrets `RCLONE_CLIENT_ID`, `RCLONE_CLIENT_SECRET`, `RCLONE_TOKEN` et les identifiants de dossiers `GDRIVE_SIFFA_FOLDER_ID`, `GDRIVE_RECORDS_FOLDER_ID`, `GDRIVE_BASE_ATHLE_FOLDER_ID`, `GDRIVE_APP_FOLDER_ID` ; `GDRIVE_MANUAL_FOLDER_ID` est facultatif.
- `.gitignore` renforcé (données, exclusions RGPD, clés, `.env`, `out/`).

### Supprimé

- Workflow `pages.yml` (déploiement du dossier `site/` commité), remplacé par `publier.yml`.
- Page unique `site/index.html` commitée, remplacée par les pages générées.

[0.1.0]: https://github.com/AthleticClubLyonnais/acl_performances/releases/tag/v0.1.0
