# ACL – Performances & records

Tableau de bord de l'Athletic Club du Lyonnais : performances de la semaine, distribution historique épreuve par épreuve, fiche athlète, comparaison de trajectoires par année de catégorie et records du club.

**Page en ligne : https://athleticclublyonnais.github.io/acl_performances/**

**Le code est public ; les données ne le sont pas.** Le dépôt ne contient aucune donnée : les données restent sur le Drive du club, lues par le workflow grâce à des secrets GitHub (`RCLONE_*`, `GDRIVE_*_FOLDER_ID`). En revanche **la page publiée contient des noms d'athlètes, dont des mineurs** : voir la section Confidentialité.

Version actuelle : **0.4.0** (voir [CHANGELOG.md](CHANGELOG.md)).

## Fonctionnement

Une seule chaîne, la même **en local** (pour vérifier et itérer) et **sous GitHub Actions** (tous les jours, puis publication sur GitHub Pages) :

```
BRONZE (brut, jamais modifié)            SILVER (toutes les performances)           GOLD (records)        SITE
 Drive PERFORMANCES_SIFFA  ─────────┐
 athle.fr, 4 semaines, 4 clubs ─────┼─►  fusion, sans doublons, SI-FFA prioritaire,  ─►  records du club  ─►  index / stade /
 Drive records, saisies, exclusions ┘    + LICENCE (club) + PROVENANCE                     + PROVENANCE         hors stade / records
```

| Couche | Contenu | En local | Sous GitHub (en plus) |
|---|---|---|---|
| **Bronze SI-FFA** | exports officiels `*.csv` du Drive (76 colonnes, sans `LICENCE`) | `out/bronze/siffa/` | |
| **Bronze athle.fr** | 4 dernières semaines des clubs 069106 (ACL), 069069 (ACT), 069104 (ACD), 069111 (ACM), un classeur par club, 76 colonnes | `out/bronze/base_athle/<Club>_performances_base_athle_latest.xlsx` | copie dans le Drive `PERFORMANCES_BASE_ATHLE` |
| **Records** | classeur des records (1er lancement), saisies manuelles, exclusions RGPD | `out/bronze/records`, `out/bronze/manuel` | |
| **Silver** | toutes les performances : SI-FFA + athle.fr absentes de SI-FFA, + `LICENCE` (club ACL / ACT / ACD / ACM) + `PROVENANCE` | `out/silver/SILVER_performances.csv` | copie dans le Drive `APP_ACL_PERFORMANCES` |
| **Gold** | uniquement les records : classeur `GOLD_records_club_latest.xlsx` et mémoire `GOLD_records_club_ACL.csv`, avec `PROVENANCE` | `out/gold/` | copie dans le Drive `APP_ACL_PERFORMANCES` ; PDF des records et point de contrôle daté dans `RECORDS_GESTION_AUTOMATIQUE` |
| **Site** | `index.html`, `stade.html`, `horsstade.html`, `records.html`, `data.js`, PDF des records | `site/` | publié sur GitHub Pages |

**PROVENANCE** : `SIFFA` (export officiel), `BASE ATHLE` (lu sur athle.fr, absent de SI-FFA), `RECORD HISTORIQUE` (record du classeur sans performance retrouvée ni dans SI-FFA ni sur athle.fr ; ajouté au silver après le calcul des records, **non compté dans les statistiques**, déjà présent dans les records).
**La règle de l'étoile** : une étoile `*` dans le site (et dans les PDF) signifie « **non contrôlé dans SI-FFA** » (pas encore confirmé par l'export) : résultat athle.fr en attente, ou record de l'historique absent de SI-FFA. **SI-FFA est prioritaire sur athle.fr** : elle disparaît d'elle-même quand l'export SI-FFA suivant contient la ligne.

```
build/
  pipeline.py       la chaîne complète (bronze → silver → gold → site), --mode local|github
  bronze.py         téléchargement Drive, lecture athle.fr, classeurs xlsx
  silver.py         club d'origine (LICENCE), doublons, PROVENANCE
  fusion_base_athle.py   fusion athle.fr / SI-FFA (SI-FFA prioritaire), licence reprise par le nom
  gold.py           records avec provenance
  memoire_records.py     mémoire des records (GOLD_records_club_ACL.csv), vérification SI-FFA (étoile)
  pdf_records.py    PDF des records (Hommes, Femmes, Mixtes ; polices et logo dans build/fonts/ et build/assets/)
  records_masters.py  records Masters par tranche (M0…M7) calculés depuis les données quand le classeur n'en a pas
  build_site.py     jeu de données (data.js) + 4 pages à partir du modèle ; contrôles de cohérence
  fetch_drive.py, fetch_base_athle.py   lecture seule du Drive et d'athle.fr, utilisables seuls
  drive_io.py       Google Drive (rclone OAuth ou compte de service) : lister, télécharger, déposer
  modeles/          modèle de performances_manuelles.csv
  check_changed.py  « faut-il reconstruire ? » (empreinte des entrées comparée à la page en ligne)
  acl_settings.py   TOUS les réglages propres à l'ACL (numéros de club, sections, périodes, semaines athle.fr)
  template.html     modèle des pages (HTML, CSS, JavaScript)
  noms_affichage.py écriture des noms (« Prénom NOM ») sur le site et dans les PDF
tests/              tests, données fictives uniquement
site/               robots.txt, .nojekyll ; les pages sont générées (jamais commitées)
out/                dossier de travail local (bronze, silver, gold) : jamais commité
.github/workflows/  publier.yml (mise à jour quotidienne + publication), ci.yml (tests, ruff), diagnostic-athle.yml (test manuel d'accès à athle.fr)
CHANGELOG.md        historique des versions
```

### Pages du site

Le site est découpé en pages qui partagent un même jeu de données (`data.js`, chargé une fois puis mis en cache) : **`index.html`** (résultats de la semaine), **`stade.html`** (par épreuve, par athlète, comparer, panorama), **`horsstade.html`** (cross, route, trail), **`records.html`** (records du club). Les onglets en haut changent de page ; le menu « Exploration » regroupe les pages stade, hors stade, fiche athlète, comparaison et panorama. Les anciens liens (`index.html#records?epreuve=…`, `athlete.html?n=…`) redirigent vers la bonne page.

### Répartition avec le package `athletics-performance`

La logique métier vit dans le package [athletics-performance](https://github.com/AthleticClubLyonnais/athletics-performance), testé séparément ; cette application ne garde que l'assemblage de la page.

| Dans le package | Dans l'application |
|---|---|
| lecture et validation des exports SI-FFA (`read_siffa_exports`), rattachement aux épreuves (`build_club_results`, `ClubResult`) | assemblage du jeu de données JSON de la page (`construire_donnees`) |
| classeur des records (`read_records_workbook`), détection des relais battus (`analyze_relays`), rapport (`unverified_records_report`) | gabarit HTML, JavaScript, style ACL |
| saisie manuelle (`read_manual_entries`), exclusions RGPD (`Exclusions`) | contrôles de publication (seuils, comparaison avec la page en ligne) |
| cross, route et trail (`build_outdoor_results`, `course_label`, `week_highlights`) : place, allure, PB, TOP 3 / 10 / 25, regroupement des éditions d'une même course | onglet « Cross · Route · Trail » (`construire_hors_stade`, JavaScript) |
| règles (vent, catégories masters, saison), formats (`format_result`) | téléchargement Drive, workflow GitHub Actions |

Pour utiliser une nouvelle version du package : `uv lock --upgrade-package athletics-performance`, puis commit de `uv.lock`. Le package lit la base athle.fr (`>=0.3.0`) ; **la fusion avec SI-FFA est dans l'application** (`build/fusion_base_athle.py`), pour garder la trace de l'origine de chaque performance.

### Réutiliser pour un autre club

Seuls `build/acl_settings.py` (numéros de club, sections, périodes) et les noms de fichiers du Drive sont propres à l'ACL ; le reste vient du package générique.

### Dossiers Drive

Dossiers du Drive du club (identifiants dans les secrets / `.env`, jamais dans le dépôt) :

| Dossier | Rôle | Accès | Secret / variable |
|---|---|---|---|
| `PERFORMANCES_SIFFA` | bronze SI-FFA : exports « Ecran » `*.csv`, un par club et par saison (sous-dossiers parcourus) | lecture | `GDRIVE_SIFFA_FOLDER_ID` |
| `RECORDS_GESTION_AUTOMATIQUE` | classeur de départ (1er lancement seulement) ; PDF des records générés | lecture ; écriture des PDF (github) | `GDRIVE_RECORDS_FOLDER_ID` |
| `RECORDS_GESTION_MANUELLE` | facultatif : `performances_manuelles.csv`, `exclusions_licences.txt` si on en a | lecture | `GDRIVE_MANUAL_FOLDER_ID` |
| `PERFORMANCES_BASE_ATHLE` | copie des 4 classeurs athle.fr | **écriture** (mode github) | `GDRIVE_BASE_ATHLE_FOLDER_ID` |
| `APP_ACL_PERFORMANCES` | silver et gold | **écriture** (mode github) | `GDRIVE_APP_FOLDER_ID` |

| Fichier | Rôle |
|---|---|
| `ACL_2027.csv`, `ACT_2026.csv`, … | exports SI-FFA « Ecran », un par club et par saison (76 colonnes ; la colonne `LICENCE` des anciens exports est tolérée). Pour mettre à jour une saison, remplacer le fichier de même nom |
| `acl_records_club_latest.xlsx` | classeur des records (feuille `Records`), copie stable écrasée à chaque calcul ; à défaut, le plus récent des `acl_records_club_AAAAMMJJ.xlsx` (anciens noms `records_club_ACL_…` acceptés) |
| `performances_manuelles.csv` | facultatif : performances ou records absents de SI-FFA, saisis à la main (modèle : `build/modeles/performances_manuelles.csv`) |
| `exclusions_licences.txt` | facultatif : athlètes à anonymiser ou retirer (voir plus bas) |

### Complément athle.fr (4 dernières semaines)

Les exports SI-FFA sont téléchargés à la main, pas tous les jours. À chaque exécution, `pipeline.py` lit sur athle.fr (base « résultats », pages publiques) les **4 dernières semaines** des clubs 069106 (ACL), 069069 (ACT), 069104 (ACD) et 069111 (ACM) avec le parseur du package, et en fait un classeur par club (`ACLyonnais_…`, `ACTassin_…`, `ACDardilly_…`, `ACMeyzieu_…_performances_base_athle_latest.xlsx`, 76 colonnes SI-FFA, **sans** `LICENCE`).

- **SI-FFA est prioritaire** : une ligne athle.fr est écartée si SI-FFA a la même date, le même athlète, la même épreuve et un résultat comparable. Les doublons entre clubs d'athle.fr sont comptés une fois.
- athle.fr n'affiche pas le numéro de licence : il est repris de l'athlète SI-FFA de même nom (l'année de naissance départage les homonymes). Un athlète inconnu de SI-FFA reste identifié par son nom.
- le journal indique combien de lignes ont été lues, déjà présentes dans SI-FFA et ajoutées, et **avertit** si une ligne athle.fr datée avant le dernier jour de l'export SI-FFA en est absente (résultat manquant dans SI-FFA, ou écart de nom d'épreuve à contrôler).
- athle.fr ne donne ni nom de compétition, ni composition des relais.
- le nombre de semaines se règle dans `build/acl_settings.py` (`SEMAINES_BASE_ATHLE`) ou par `--semaines`.
- si athle.fr est indisponible ou refuse les serveurs GitHub pour un club, ses lignes manquent simplement (avertissement dans le journal) ; la page est construite avec SI-FFA et les autres clubs.

### Club d'origine (colonne `LICENCE` du silver)

Le club (ACL, ACT, ACD, ACM) n'est plus rempli par l'extraction SI-FFA mais par le silver, dans cet ordre : libellé du club (« TASSI », « MEYZI », « DARDIL », « LYONNAIS » ; un établissement scolaire « Col Tassin… » n'est jamais la section), numéro de club d'une section, autres performances du même athlète (même licence, même saison), relayeurs d'un relais retrouvés par leur nom, à défaut ACT avant la saison 2019-2020 et ACL ensuite. Une colonne `LICENCE` encore présente dans d'anciens exports est lue comme point de départ, puis complétée par ces règles.

### Étiquette de club et étoile

Le trigramme du club d'origine (ACL, ACD, ACM, ACT) s'affiche à côté de chaque athlète des tables de records (grille, liste, version mobile). Pour un record du classeur sans performance retrouvée dans les données, on prend le club le plus fréquent de l'athlète du même nom ; aucune étiquette s'il est inconnu des données. La colonne `LICENCE` des exports (ACL, ACD, ACM, ACT) alimente une étiquette discrète aux couleurs de la charte (ACL vert #007377, ACT or #C59228, ACM bordeaux #8E2C35, ACD menthe #8FD0C5 ; texte noir sur or et menthe) à côté du nom de l'athlète : vignettes de la semaine, page Records (grille et liste). Pour un record du classeur, le club est celui de la performance retrouvée dans les données ; sans correspondance (records anciens, relais non retrouvés, saisies manuelles) aucune étiquette n'est affichée.

### Panorama

Onglet « Panorama » : athlètes classés par nombre de performances (régularité), par meilleure cotation (colonne `POINT`, valeurs > 1 500 ignorées) ou par nombre de performances par niveau (colonne `NIVEAU` : IA, IB, N1 à N4, IR, R, D). Filtres : saison, sexe, club d'origine (`LICENCE`), catégories, groupe d'épreuves, nom. Adresse partageable, ex. `#panorama?vue=niv&saison=2027&club=ACT`.

### Doublons

Les lignes identiques présentes dans plusieurs fichiers (même compétition, athlète, épreuve, performance, série : athlètes présents dans les exports ACL et ACT) sont supprimées dès le silver ; les lignes athle.fr déjà dans SI-FFA aussi. Le journal indique les nombres.

### Mise en place (une fois)

1. **Accès Google** : un compte autorisé avec rclone (`RCLONE_CLIENT_ID`, `RCLONE_CLIENT_SECRET`, `RCLONE_TOKEN`, obtenus avec `rclone config show`) ou un compte de service (`GDRIVE_SA_KEY` / `GDRIVE_SA_KEY_FILE`).
2. **Droits Drive** : lecture sur les dossiers d'entrée, écriture sur les dossiers de sortie (mode github). Les détails propres au club ne sont pas dans le dépôt.
3. **Local** : `.env` (ignoré par git) : `RCLONE_CLIENT_ID`, `RCLONE_CLIENT_SECRET`, `RCLONE_TOKEN` et les identifiants de dossiers (la fin de leur adresse Drive), voir `.env.example`.
4. **Secrets GitHub** (*Settings → Secrets and variables → Actions*) : `RCLONE_CLIENT_ID`, `RCLONE_CLIENT_SECRET`, `RCLONE_TOKEN`, `GDRIVE_SIFFA_FOLDER_ID`, `GDRIVE_RECORDS_FOLDER_ID`, `GDRIVE_BASE_ATHLE_FOLDER_ID`, `GDRIVE_APP_FOLDER_ID` (`GDRIVE_MANUAL_FOLDER_ID` facultatif).
5. *Settings → Pages → Source : GitHub Actions*, puis *Actions → Mise à jour et publication → Run workflow*.

### Contrôles avant publication

`build_site.py` s'arrête **sans rien publier** (la page précédente reste en ligne) si : un CSV n'a plus les colonnes attendues, le nombre de performances baisse de plus de 2 % par rapport à la page en ligne, la dernière date recule, il manque une feuille ou une colonne du classeur, ou la catégorie des athlètes devient incohérente. Les avertissements (épreuves absentes du classeur, athlètes sans année de naissance, noms d'épreuve en double dans le classeur, licences d'exclusion introuvables) s'affichent dans le journal de l'Action. Un échec envoie un e-mail GitHub aux administrateurs du dépôt. Lancement manuel avec « force » pour passer outre.

### Relais

Les relais sont lus dans SI-FFA (`CATEG_RELAIS` pour la catégorie, composition de l'équipe dans `DETAIL_RELAIS` pour le sexe : relayeurs tous F, tous M ou mixtes). Chaque relais est comparé au record de relais du classeur (même épreuve, même catégorie, même sexe ; les records « Mixte » sont traités à part) :

- plus rapide que le record, et postérieur à sa date : **record battu**. Le record effectif de la page Records devient ce relais (pastille « Nouveau »), une vignette « Record club relais » apparaît dans les résultats de la semaine concernée, et la ligne figure dans le rapport (`RELAIS BATTU`) ;
- le temps du record est retrouvé dans les données : la date exacte est ajoutée à la ligne du record ;
- cas à contrôler (rapport) : `RELAIS A VERIFIER` (meilleur que le record mais antérieur à sa date, ou sexe de l'équipe illisible), `RELAIS EGALE`, `RELAIS SANS RECORD AU CLASSEUR` (nouvelle catégorie), `RELAIS NON RETROUVE` (record du classeur absent des données).

### Saisie manuelle

`performances_manuelles.csv` (dans le dossier Drive) permet d'ajouter une performance individuelle ou un relais absents de SI-FFA. Le fichier contient en commentaire (`#`) la description des colonnes et un exemple individuel et un exemple relais. Une performance individuelle entre dans les statistiques, les classements et les résultats de la semaine, et devient record si elle bat le classeur. Un relais saisi suit les règles ci-dessus. Une ligne déjà présente dans SI-FFA est ignorée, donc on peut laisser les anciennes lignes. Une ligne erronée (épreuve inconnue, performance illisible, date invalide…) **bloque la publication** et le journal indique la ligne et le motif.

### Rapport des records non vérifiés

À chaque génération, `--rapport` écrit un CSV des records du classeur sans confirmation dans l'historique SI-FFA : `NON RETROUVE` (record individuel absent des données, avec la période : avant 2003, 2003-2019 historique Tassin seul, 2020 et après), plus les lignes `RELAIS …` décrites ci-dessus. Les noms sont anonymisés selon le fichier d'exclusions. Sous GitHub Actions, il est disponible dans l'exécution, rubrique *Artifacts* (`rapport-records-non-verifies`, 30 jours, visible par les membres du dépôt).

### Commandes (Taskfile)

Les commandes courantes sont regroupées dans [Taskfile.yml](Taskfile.yml) ([task](https://taskfile.dev/installation/)) : `task` liste tout.

| Commande | Rôle |
|---|---|
| `task install` | installer les dépendances |
| `task build` / `task rebuild` | tout reconstruire en local / rejouer sans rien retélécharger |
| `task open` | ouvrir le site généré |
| `task check` | lint + tests, comme la CI (avant un push) |
| `task reseed` | repartir du classeur de `RECORDS_GESTION_AUTOMATIQUE` |
| `task upgrade:pkg` | mettre à jour `athletics-performance` |
| `task athle` | relire athle.fr depuis un poste local et déposer les classeurs sur le Drive (sans rien construire) |
| `task release VERSION=0.4.0` | contrôler puis créer et pousser le tag `v0.4.0` |

### Utilisation en local

Prérequis : Python ≥ 3.13 et [uv](https://docs.astral.sh/uv/). Une fois : `cp .env.example .env`, le remplir (accès rclone `RCLONE_*`, identifiants des dossiers Drive : voir « Mise en place »), puis `uv sync --group dev`.

```bash
uv run python build/pipeline.py                  # tout : Drive + athle.fr → bronze, silver, gold, site. N'écrit rien dans le Drive.
uv run python build/pipeline.py --skip-drive --skip-athle   # rejouer sans rien retélécharger (itérer sur le site, le silver)
uv run python build/pipeline.py --semaines 2     # une autre durée pour athle.fr
uv run pytest                                    # tests (données fictives)
uv run ruff check build tests                    # lint (comme la CI)
```
Ouvrir ensuite `site/index.html` dans un navigateur (aucun serveur nécessaire). Les fichiers intermédiaires sont dans `out/` : on peut ouvrir le silver (CSV `;`), le gold (xlsx) et les classeurs athle.fr pour contrôler. Quand tout est correct, `git push` : le workflow GitHub refait la même chose et publie.

Options utiles : `--force` (écrire les pages malgré un contrôle en échec), `--previous URL` (comparer à la page en ligne), `--mode github` (dépose aussi dans le Drive : classeurs athle.fr, silver, gold, mémoire des records, PDF, point de contrôle ; demande un accès en écriture aux dossiers de sortie), `--reseed-records` (repartir du classeur de `RECORDS_GESTION_AUTOMATIQUE`), `--only-if-changed` (ne rien faire si les entrées sont celles de la page en ligne).

### Liens directs

La page lit son adresse au chargement, et le bouton « 🔗 Copier le lien » donne l'adresse exacte de la vue affichée. Format : `<page>.html#vue?paramètre=valeur` (la page est celle de la vue : `index.html`, `stade.html`, `horsstade.html`, `records.html`).

| Vue | Exemple |
|---|---|
| Records d'une épreuve | `records.html#records?epreuve=100m&sexe=F` (aussi `famille=courses|marche|sauts|lancers|combi|relais`, `cats=masters`, `q=texte`) |
| Page d'une épreuve | `stade.html#epreuve?epreuve=100m&sexe=F&cat=SE` |
| Fiche d'un athlète | `stade.html#athlete?n=prenom-nom` (jamais le numéro de licence ; pas de lien pour un athlète anonymisé) |
| Résultats d'une semaine | `index.html#semaine?date=2026-11-16&filtre=top3` |

Les anciens liens (`index.html#records?…`, `athlete.html?n=…`, `semaine.html`, `epreuve.html`) redirigent vers la bonne page ; `records.html?epreuve=100m&sexe=F` ouvre directement ces records. Le nom d'épreuve est celui du classeur de records ; un renommage dans le classeur casse les anciens liens.

### Droit d'opposition (RGPD)

`exclusions_licences.txt` : une licence par ligne, `#` pour les commentaires.

```
1234567                 # anonymisé : performances conservées, nom → « Athlète anonyme n° X », année de naissance retirée
7654321;supprimer       # toutes les performances de l'athlète sont retirées
```
Le nom est aussi remplacé dans les relais et les détenteurs de records du classeur. **Ce fichier ne doit jamais être dans le dépôt** (il est dans `.gitignore`) : il reste dans le dossier Drive. Une rubrique « À propos et vos droits (RGPD) » est affichée en bas de la page ; l'adresse de contact se règle avec la constante `CONTACT_RGPD` du modèle.

## Règles de calcul

- Quantile : part des performances de la même épreuve, du même sexe et de la même catégorie que la performance dépasse (égalités pour moitié).
- Résultats de la semaine : chaque performance est comparée à l'historique **d'avant la semaine** (jamais au futur). Record du club = meilleure performance de l'épreuve toutes catégories ; record de catégorie = record de la catégorie (il faut un record au classeur antérieur à la semaine ou au moins 10 performances antérieures). Top 3 (club ou catégorie) : rang ≤ 3 avec au moins 30 performances comparables. Les records effectifs combinent le classeur et la meilleure performance valide des données si elle est meilleure. Si un record est battu plusieurs fois dans la semaine, seule la meilleure performance garde le badge (par épreuve, sexe et catégorie, puis au niveau du club) ; les autres restent affichées avec leurs PB et Top 3. Les vignettes sont affichées par pages de 50 (◀ Précédent / Suivant ▶).
- Vent supérieur à +2,0 m/s (50 m à 200 m, haies, longueur, triple saut) : performance conservée, exclue des records, classements et records personnels.
- Chronos manuels convertis en équivalent électronique ; salle et plein air séparés.
- Année de catégorie = saison (année de fin) moins année de naissance (BE1, BE2, MI1…).
- Historique : AC Tassin de 2003 à 2019, puis ACL et ses sections (ACT, ACD, ACM) depuis 2020 ; ACD présent depuis 2020, ACM depuis 2025 ; aucune donnée avant 2003.

## Confidentialité (RGPD)

- **Rendre le dépôt public ne publie aucune donnée** (aucun fichier de données n'est commité ; vérifier l'historique git avant le passage en public : un CSV ou un classeur commité par erreur y resterait visible). **En revanche la page GitHub Pages est publique pour tout le monde dès qu'elle est déployée**, dépôt privé ou non (sauf GitHub Enterprise Cloud). Elle montre noms, performances, lieux et dates, dont ceux de mineurs, et les résultats d'athle.fr (déjà publics) y sont ajoutés. Pour un usage sans diffusion publique : version allégée ou accès protégé (voir options ci-dessous).
- La page contient les noms de nombreux athlètes, dont des mineurs, avec leurs performances, lieux et dates. Les années de naissance sont utilisées par le calcul des catégories.
- Droit d'opposition : fichier d'exclusions par licence (anonymisation ou suppression), appliqué à chaque génération ; mention d'information dans la page.
- Options : héberger derrière un accès protégé (Cloudflare Access, Netlify avec mot de passe, serveur du club), ne diffuser le fichier qu'aux coachs et au bureau, ou publier une version allégée (records et faits marquants, athlètes mineurs anonymisés).
- `robots.txt` et `noindex` limitent l'indexation par les moteurs de recherche mais ne protègent pas l'accès.

## Licence

Code : aucune licence n'est encore choisie (fichier `LICENSE` à ajouter, ex. MIT ou AGPL) ; en l'absence de licence, tous droits réservés. Données issues de SI-FFA et d'athle.fr (FFA), non redistribuées par ce dépôt.

## Épreuves combinées

Les **totaux de points** des épreuves combinées (triathlon, pentathlon, heptathlon, octathlon, décathlon, en salle ou en plein air) sont lus dans les exports SI-FFA (performance du type « 4 539 pts ») et rattachés aux épreuves du classeur de records. Ils apparaissent comme n'importe quelle épreuve (distribution, historique, athlète, records), avec la valeur en points. Les performances des sous-épreuves (50 m, longueur, poids…) restent attribuées aux épreuves individuelles. Non repris : tétrathlon, pentathlon plein air des masters, Kid Athlé et autres formules de jeunes, absents du classeur de records.


## Mémoire des records

`GOLD_records_club_ACL.csv` (dans `APP_ACL_PERFORMANCES`) est la base des records : le pipeline le relit à chaque lancement, le met à jour avec les performances SI-FFA / athle.fr, puis le redépose. Le classeur de `RECORDS_GESTION_AUTOMATIQUE` ne sert qu'au tout premier lancement, ou avec `--reseed-records` pour repartir de lui. Colonne `verification` : `RETROUVE SIFFA` (record dans SI-FFA) ou `NON RETROUVE` (pas, ou pas encore : étoile `*`). Les PDF (`Records-ACL-Hommes/Femmes/Mixtes.pdf`) sont générés dans `site/pdf/` et déposés dans `RECORDS_GESTION_AUTOMATIQUE` en mode github.

Chaque exécution GitHub dépose aussi une copie datée `records_club_ACL_AAAAMMJJ.csv` dans `RECORDS_GESTION_AUTOMATIQUE` (écrasée si plusieurs exécutions le même jour) : points de contrôle de l'évolution des records. Pour repartir d'un ancien état, recopier le fichier voulu dans `APP_ACL_PERFORMANCES` sous le nom `GOLD_records_club_ACL.csv`.
