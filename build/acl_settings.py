"""Réglages propres à l'ACL.

La bibliothèque `athletics-performance` est générique : tout ce qui est spécifique au club
(numéros de club FFA, sections, périodes d'historique) est regroupé ici, et nulle part ailleurs.
Pour réutiliser l'application dans un autre club, ce fichier est le seul à adapter
(avec les noms de fichiers du Drive, voir README).
"""

from athletics_performance import ClubSections

# Numéros FFA des quatre clubs, avec l'étiquette « club d'origine » affichée dans la page.
# 069106 est le club « parapluie » : ses exports SI-FFA contiennent aussi des lignes des sections.
CLUBS = (
    ("069106", "ACL"),
    ("069069", "ACT"),
    ("069104", "ACD"),
    ("069111", "ACM"),
)

ACL_SECTIONS = ClubSections(
    numbers={"069069": "ACT", "069104": "ACD", "069111": "ACM"},
    label_words=(("TASSIN", "ACT"), ("DARDIL", "ACD"), ("MEYZIEU", "ACM"), ("LYONNAIS", "ACL")),
)

# Périodes de l'historique, pour le rapport des records non retrouvés.
ACL_PERIODES = (
    (0, "avant 2003 (hors CSV)"),
    (2003, "2003-2019 (Tassin seul)"),
    (2020, "2020 et après"),
)

# Étiquettes de club dans l'ordre des index du JSON de la page ('' = aucune). Cet ordre est lié aux
# couleurs du modèle (classes CSS k1 à k4) : ne pas le changer sans adapter template.html.
ETIQUETTES = ("", "ACL", "ACD", "ACM", "ACT")

# Catégories regroupées dans une autre (statistiques, records, hors stade, PDF) : au club, les M0 (35-39 ans)
# comptent avec les seniors ; la partie Masters commence donc à M1 (40 ans).
CATEGORIES_REGROUPEES = {"M0": "SE"}

# Base athle.fr : nombre de semaines relues à chaque génération, pour compléter les exports SI-FFA
# (qui ne sont pas téléchargés tous les jours). SI-FFA reste prioritaire.
SEMAINES_BASE_ATHLE = 4

# Nom des classeurs athle.fr déposés dans le Drive : <NomClub>_performances_base_athle_latest.xlsx
NOMS_FICHIERS = {"ACL": "ACLyonnais", "ACT": "ACTassin", "ACD": "ACDardilly", "ACM": "ACMeyzieu"}
