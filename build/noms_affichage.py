"""Écriture des noms d'athlètes : toujours « Prénom NOM » (site, PDF, fichiers gold), quelle que soit la casse d'origine du classeur."""

import re


def prenom_nom(a):
    """« Nom Prénom » (casse variable : BOUDRY Camille, SEILLER ANAIS, Vignet Thomas) → « Prénom NOM ».

    Si le nom est en majuscules en tête (BOUDRY Camille), c'est lui ; sinon le dernier mot est le prénom
    (les prénoms composés avec trait d'union restent entiers). Déjà « Prénom NOM » (nom en majuscules à la fin), un seul mot ou un
    athlète anonymisé : texte rendu tel quel, donc la fonction peut être appliquée plusieurs fois sans effet."""
    t = re.sub(r"\s+-\s+", "-", (a or "").strip()).split()          # « MARIE - HARDY » → « MARIE-HARDY »
    if len(t) < 2 or (a or "").startswith("Athlète anonym") or (t[-1].isupper() and not t[0].isupper()):
        return (a or "").strip()
    tete = 0
    while tete < len(t) - 1 and t[tete].isupper() and not t[-1].isupper():
        tete += 1
    k = tete or len(t) - 1
    return f"{'-'.join(w.capitalize() for w in ' '.join(t[k:]).split('-'))} {' '.join(t[:k]).upper()}"


def noms_relais(a, maxi=None, detail=False, nom_complet=None):
    """Équipe d'un relais, chaque nom en « Prénom NOM ».

    detail=False (PDF) : noms seuls, sans catégories entre parenthèses ni temps de l'Ekiden, tronqués à `maxi` caractères.
    detail=True (site) : tout est conservé, « NOM Prénom (CAF/09) » devient « Prénom NOM (CAF/09) ».
    nom_complet : fonction qui écrit un nom (par défaut prenom_nom) ; le site lui passe une recherche dans ses athlètes connus."""
    nom_complet = nom_complet or prenom_nom
    noms = []
    for morceau in (a or "").split(","):
        m = re.match(r"^(\s*\d+-)?([^(/]*?)(\s*[(/].*)?$", morceau, re.S)
        debut, nom, suite = (m.group(1) or "").strip(), m.group(2).strip(), m.group(3) or ""
        if not nom:
            continue
        noms.append(f"{debut}{nom_complet(nom)}{suite.rstrip()}" if detail else nom_complet(nom))
    t = ", ".join(noms)
    return t if not maxi or len(t) <= maxi else t[: maxi - 3].rsplit(",", 1)[0] + " …"
