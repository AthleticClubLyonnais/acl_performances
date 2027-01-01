# Changelog

Toutes les évolutions notables de l'application sont consignées ici.
Format inspiré de [Keep a Changelog](https://keepachangelog.com/fr/1.1.0/), versions selon [SemVer](https://semver.org/lang/fr/).

Le package [`athletics-performance`](https://github.com/AthleticClubLyonnais/athletics-performance) (logique métier) est versionné séparément ; cette version utilise la 0.3.0.

## [0.4.3] - 2027-01-01

Les M0 comptent avec les seniors et les grands tableaux défilent plus facilement sur ordinateur.

### Modifié

- Les M0 (35-39 ans) sont regroupés avec les seniors (SE) partout : statistiques, records, hors stade et PDF. La partie Masters commence à M1 (40 ans). Réglage : `CATEGORIES_REGROUPEES` dans `acl_settings.py`.
- Un record « Masters » établi par un M0 est remplacé par le meilleur record des tranches M1 à M7.

### Ajouté

- Ordinateur : réglettes de défilement horizontal au-dessus des tableaux larges et en bas de la fenêtre ; dans la grille des records, les catégories restent visibles pendant le défilement.

### Corrigé

- Fiche athlète : les faits marquants n'affichent plus « 0 TOP 3 ».

## [0.4.2] - 2026-12-28

Affichage mobile corrigé et records de catégorie mieux identifiés dans la page de la semaine.

### Ajouté

- Page de la semaine : badge « 1er record » (avec la catégorie) quand aucune performance antérieure du club n'existe dans la catégorie ; l'ancien record de la catégorie est rappelé dans le détail d'un record battu.

### Modifié

- Un record de catégorie est détecté même avec peu de performances antérieures (5 km CA, triple saut JU, tranches de Masters…), dès que la table des records contient une référence pour la catégorie.
- Bouton « Copier le lien » réduit à une icône ronde sur mobile.
- Axe des saisons de la trajectoire : libellés plus espacés pour éviter les chevauchements.

### Corrigé

- Mobile : plus aucun élément ne dépasse de l'écran (recherche, bandeau, sélecteurs, boutons d'action, cartes) ; la page ne dézoome plus.
- Mobile : les épreuves de la fiche athlète s'affichent en blocs au lieu d'un tableau coupé à droite, et le graphique de position n'est plus rogné.
- Mini-distribution : le texte de la meilleure performance reste dans le cadre sur écran étroit.

## [0.4.1] - 2026-12-21

Corrections de cohérence sur les classements, les fiches athlètes et les pages hors stade.

### Ajouté

- Titre stable « ACL Performances & Records » et favicon en haut des onglets du navigateur.
- Dans les faits marquants d'une fiche athlète, synthèse des podiums hors stade : TOP 1, TOP 3 et TOP 10 sur l'ensemble des courses.
- Légende des participations hors stade distinguant les athlètes des catégories Éveil athlé/Poussins des autres catégories.

### Modifié

- Les rangs de la page de la semaine sont calculés jusqu'à la fin de la semaine incluse, sans utiliser les performances futures.
- Les faits marquants d'une fiche athlète privilégient les records battus, puis les TOP 3 club/catégorie.
- Les participations hors stade sont comptées séparément pour les catégories Éveil athlé/Poussins ; elles ne sont plus présentées comme des résultats du club.

### Corrigé

- Enregistrement des records clubs absents du détail d'une catégorie (notamment certaines épreuves longues ou catégories), afin qu'une meilleure performance du club soit signalée comme record.
- Graphique des participations hors stade par édition : les Éveils athlé/Poussins sont représentés séparément et excluent les résultats détaillés du club.

## [0.4.0] - 2026-12-20

Refonte graphique (bandeau vert, recherche globale, pages titrées), navigation par menu « Exploration », fiche athlète complète (stade, route, hors stade) et histogrammes qui distinguent les performances au vent non homologuées.

### Ajouté

- **Refonte graphique** (`build/template.html`) : bandeau vert plein avec logo, onglets plats et bandeau de chiffres clés ; titres de page, contrôles en pastilles, cartes arrondies ; flux de la semaine en liste avec jauge de position et lieu de la performance ; grille de records épurée ; adaptée aux petits écrans.
- **Recherche globale** dans le bandeau : athlètes, épreuves et courses hors stade, avec liens directs vers les fiches.
- **Menu « Exploration »** (`build/template.html`) : un seul onglet déroulant regroupe « Par épreuve » (stade, piste, salle et route ; hors stade), « Par athlète » (fiche, comparaison de deux athlètes) et « Vue d'ensemble » (panorama du club). Il se ferme sur `Échap` ou un clic à l'extérieur et passe sur une colonne sur mobile.
- **Fiche athlète** :
  - toutes les performances de l'athlète : stade, route et cross/trail (hors stade), avec filtre par famille d'épreuves et compteurs par type ;
  - en-tête avec catégorie, sexe, club, année de naissance et saisons ;
  - tableau des meilleures performances par épreuve, avec **jauge** de position dans la distribution du club (trait jaune = record) ; un clic sur une ligne déplie la distribution détaillée et la trajectoire par année de catégorie ;
  - section « Cross, trail et courses hors stade » (place et allure issues d'athle.fr), limitée aux plus récentes avec un bouton pour tout afficher ; les courses déjà présentes dans les épreuves de route ne sont pas comptées deux fois ;
  - mise en page en deux colonnes (tableaux par famille d'épreuves, « Comparer à » même catégorie ou toutes catégories) et détail d'une épreuve présenté dans un encadré ;
  - message explicite quand aucune performance n'est exploitable ; la recherche et les liens depuis les autres onglets trouvent aussi les athlètes présents seulement en hors stade.
- **Trajectoire par âge** : trait du record du club et repère de légende adapté aux petits écrans.

### Modifié

- Les anciens onglets « Stade » et « Hors stade » deviennent des entrées du menu « Exploration » (l'onglet reste actif pendant la navigation dans ses pages).
- **Histogrammes** (épreuve, distribution) : les performances avec vent > 2 m/s, non homologuées, sont hachurées à droite du record au lieu d'étirer l'échelle ; l'axe horizontal est gradué en valeurs rondes et la note sous le graphique précise leur nombre.
- **Trajectoire par âge** : le haut du graphique est borné au record du club ; les performances au vent restent visibles en pointillés mais ne sont pas prises dans l'échelle.

## [0.3.0] - 2026-12-20

Records Masters par tranche d'âge, lecture d'athle.fr plus robuste et commande dédiée pour alimenter le Drive depuis un poste local.

### Ajouté

- **Records Masters par tranche** (`build/records_masters.py`) : pour chaque épreuve du classeur, le meilleur résultat valide de chaque tranche M0…M7 absente du classeur est calculé depuis les données SI-FFA (année de naissance) ; le record « Masters » (toutes tranches) est aligné sur le meilleur record de tranche. Recalculé à chaque construction, jamais stocké dans la mémoire des records.
- **Option `--athle-seulement`** de `pipeline.py` et **`task athle`** : relit athle.fr (4 clubs) et dépose les classeurs dans `PERFORMANCES_BASE_ATHLE` sans rien construire, pour que le workflow quotidien les intègre ; code de sortie 1 si un club reste illisible.
- **Reprises automatiques** sur les erreurs passagères d'athle.fr (délai dépassé, coupure, HTTP 429 ou 5xx) : 3 essais avec attente croissante ; un refus explicite (403, 404…) n'est pas relancé.
- Tests : reprises réseau, `--athle-seulement`, records Masters (`tests/test_masters.py`).

### Modifié

- **PDF des records** : colonne « Masters » (35 ans et +) à la place de « Vétérans », et section « Masters - Détail » pour les tranches.
- Avec `--athle-seulement`, la reprise d'une copie du Drive est désactivée (on ne redépose que des données fraîchement lues).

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

[0.4.3]: https://github.com/AthleticClubLyonnais/acl_performances/compare/v0.4.2...v0.4.3
[0.4.2]: https://github.com/AthleticClubLyonnais/acl_performances/compare/v0.4.1...v0.4.2
[0.4.1]: https://github.com/AthleticClubLyonnais/acl_performances/compare/v0.4.0...v0.4.1
[0.4.0]: https://github.com/AthleticClubLyonnais/acl_performances/compare/v0.3.0...v0.4.0
[0.3.0]: https://github.com/AthleticClubLyonnais/acl_performances/compare/v0.2.0...v0.3.0
[0.2.0]: https://github.com/AthleticClubLyonnais/acl_performances/compare/v0.1.0...v0.2.0
[0.1.0]: https://github.com/AthleticClubLyonnais/acl_performances/releases/tag/v0.1.0
