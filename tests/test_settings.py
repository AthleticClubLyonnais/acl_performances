import acl_settings
from athletics_performance.siffa import section_of_club


def test_four_clubs_with_unique_numbers_and_labels():
    numeros = [n for n, _ in acl_settings.CLUBS]
    labels = [label for _, label in acl_settings.CLUBS]
    assert len(set(numeros)) == len(numeros) == 4
    assert labels == ["ACL", "ACT", "ACD", "ACM"]
    assert all(len(n) == 6 and n.startswith("069") for n in numeros)


def test_labels_order_matches_page_indexes():
    # le JSON de la page repère un club par sa position : '' (aucun) puis ACL, ACD, ACM, ACT (couleurs k1 à k4 du modèle)
    assert acl_settings.ETIQUETTES == ("", "ACL", "ACD", "ACM", "ACT")


def test_sections_are_the_three_clubs_other_than_the_umbrella():
    assert set(acl_settings.ACL_SECTIONS.numbers.values()) == {"ACT", "ACD", "ACM"}
    assert "069106" not in acl_settings.ACL_SECTIONS.numbers


def test_section_deduced_from_label():
    assert section_of_club("", "AC TASSIN", acl_settings.ACL_SECTIONS) == "ACT"
    assert section_of_club("069106", "ATHLETIC CLUB DU LYONNAIS", acl_settings.ACL_SECTIONS) == "ACL"


def test_periods_are_increasing():
    debuts = [d for d, _ in acl_settings.ACL_PERIODES]
    assert debuts == sorted(debuts)


def test_every_club_label_has_an_index():
    assert {label for _, label in acl_settings.CLUBS} <= set(acl_settings.ETIQUETTES)
