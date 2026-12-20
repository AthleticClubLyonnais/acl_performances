# Changelog

Toutes les évolutions notables de l'application sont consignées ici.
Format inspiré de [Keep a Changelog](https://keepachangelog.com/fr/1.1.0/), versions selon [SemVer](https://semver.org/lang/fr/).

Le package [`athletics-performance`](https://github.com/AthleticClubLyonnais/athletics-performance) (logique métier) est versionné séparément ; cette version utilise la 0.3.0.

## [0.2.0] - 2026-12-20

PDF des records refondus, noms d'athlètes homogènes et reprise des classeurs athle.fr depuis le Drive quand athle.fr est inaccessible depuis GitHub.

### Ajouté

- **Reprise depuis le Drive** : si athle.fr est illisible pour un club (serveurs GitHub bloqués), le workflow reprend la dernière copie du dossier `PERFORMANCES_BASE_ATHLE` ; avertissement `::warning::` si elle a plus de 3 jours, et la copie reprise n'est pas redéposée.
- **Option `--maj-base-athle-drive`** de `pipeline.py` : dépose dans `PERFORMANCES_BASE_ATHLE` les classeurs athle.fr qui viennent d'être lus (à lancer depuis un poste où athle.fr répond).
- **Workflow manuel `diagnostic-athle.yml`** : teste l'accès à athle.fr depuis les serveurs GitHub (IPv4/IPv6, User-Agent, site témoin) ; ne publie rien et n'utilise aucun secret.
- **`build/noms_affichage.py`** : écriture « Prénom NOM » pour les athlètes et les équipes de relais.
- **PDF** : bande ACL avec logo, bandeau de famille d'épreuves, pied de page « n / N », polices Liberation Sans (licence OFL incluse), légende des couleurs.
- Tests : copie Drive reprise, mise en page et ordre des PDF, noms en « Prénom NOM » (57 tests).

### Modifié

- **PDF des records** : familles d'épreuves dans l'ordre de la page web, épreuves par distance croissante, lignes masters présentées à part, colonnes de catégories adaptées aux données, cadre jaune pour un record battu dans les 3 derniers mois, fond vert pour le meilleur résultat toutes catégories.
- **Noms des records et des relais** (site, PDF, gold) : « Prénom NOM » partout, quelle que soit la casse du classeur ; l'écriture d'un athlète connu des données est prioritaire.
- **Étoile** : libellé « non contrôlé dans SI-FFA » (au lieu de « pas encore dans SI-FFA ») sur le site et dans les PDF.
- Record « récent » : établi dans les 3 derniers mois, par rapport à la dernière date des données.

### Corrigé

- Les 24 heures sont rangées à 200 km (et non 15 km) dans l'ordre des épreuves de la page.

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

[0.2.0]: https://github.com/AthleticClubLyonnais/acl_performances/compare/v0.1.0...v0.2.0
[0.1.0]: https://github.com/AthleticClubLyonnais/acl_performances/releases/tag/v0.1.0
