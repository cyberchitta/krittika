"""The place-mention rules, one example per rule, on sentences from the Vengi translations."""

from extract.places import mentions


def table(text: str) -> list[tuple[str, str, str, str]]:
    return [(m.name, m.rule, m.role, m.container) for m in mentions(text)]


def test_granted_village_with_its_district() -> None:
    text = (
        "Let it be known to you that we have donated the village named Puloṁbūra "
        "in the Guddavādi district [viṣaya], converted into a rent-free holding."
    )
    assert table(text) == [
        ("Puloṁbūra", "named", "granted", "Guddavādi district [viṣaya]"),
        ("Guddavādi", "unit-after", "administrative unit", ""),
    ]


def test_grant_verb_after_the_village() -> None:
    assert table("The village named Ciṁbuluru has been given to him.") == [
        ("Ciṁbuluru", "named", "granted", ""),
    ]


def test_hamlets_listed_with_the_granted_village() -> None:
    text = (
        "we have granted the village named Tāṇḍikoṇḍa, together with its hamlets "
        "named Ammalapūṇḍi, Gollapūṇḍi, Āsuvulapaṟṟu and so on"
    )
    assert [(n, role) for n, _, role, _ in table(text)] == [
        ("Tāṇḍikoṇḍa", "granted"),
        ("Ammalapūṇḍi", "granted"),
        ("Gollapūṇḍi", "granted"),
        ("Āsuvulapaṟṟu", "granted"),
    ]


def test_boundary_clause() -> None:
    text = (
        "To the north, the village named Muṁjuṇūru. To the east, the border is "
        "none other than the border of Tāḻugummi."
    )
    assert table(text) == [
        ("Muṁjuṇūru", "named", "boundary", ""),
        ("Tāḻugummi", "border-of", "boundary", ""),
    ]


def test_residence_of_a_donee() -> None:
    text = "to Veṇamaśarman, resident of Penpaṇḍuru, of the Kauśika gotra"
    assert table(text) == [("Penpaṇḍuru", "resident-of", "residence", "")]


def test_addressees_reside_in_a_village() -> None:
    text = "the territorial overseers [rāṣṭrakūṭa]—who reside in the village named Ḻūḷā"
    assert table(text) == [("Ḻūḷā", "named", "residence", "")]


def test_rivers_either_side_of_the_word() -> None:
    text = "on the southern bank of the [river] Bhīmarathī. To the west, the Nijjhara river."
    assert [(n, role) for n, _, role, _ in table(text)] == [
        ("Bhīmarathī", "river"),
        ("Nijjhara", "river"),
    ]


def test_a_district_the_addressees_live_in_is_no_container() -> None:
    text = "I have given the village named Nāgiyapūṇḍi, located within your district."
    assert table(text) == [("Nāgiyapūṇḍi", "named", "granted", "")]


def test_a_mention_no_rule_places_is_kept_without_a_role() -> None:
    assert table("There is a village named Vleṇṭūra.") == [
        ("Vleṇṭūra", "named", "", ""),
    ]
