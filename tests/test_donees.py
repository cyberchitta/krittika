"""The donee rules, on sentences from the Vengi translations."""

from extract.donees import collectives, donees


def fields(text: str) -> list[tuple[str, str, str, str, str, str]]:
    return [
        (d.name, d.gotra_raw, d.school_raw, d.residence, d.father, d.grandfather)
        for d in donees(text)
    ]


def test_a_donee_with_every_field() -> None:
    text = (
        "we have given the village to Śrīdharaśarman of the Bhāradvāja gotra and "
        "the Taittirīya school, a resident of Ayyavoḷu, grandson of Viṣṇuśarman "
        "and son of Vennaśarman."
    )
    assert fields(text) == [
        (
            "Śrīdharaśarman",
            "Bhāradvāja",
            "Taittirīya school",
            "Ayyavoḷu",
            "Vennaśarman",
            "Viṣṇuśarman",
        ),
    ]


def test_the_kings_gotra_is_not_a_donees() -> None:
    text = (
        "the Calukyas, who are of the Mānavya gotra; we have given the village "
        "to Rudraśarman, a resident of Asanapura who belongs to the Gautama gotra."
    )
    assert fields(text) == [("Rudraśarman", "Gautama", "", "Asanapura", "", "")]


def test_belongs_to_does_not_open_a_donee() -> None:
    text = "we have given it to Agniśarman, who belongs to the Kauśika gotra."
    assert [d.name for d in donees(text)] == ["Agniśarman"]


def test_honorifics_and_glosses_are_not_the_name() -> None:
    text = (
        "we have given the village to the Master [bhaṭṭāraka] Devaṣarman of the "
        "Hārita gotra, son of the Reverend Kumāraśarman."
    )
    assert fields(text) == [("Devaṣarman", "Hārita", "", "", "Kumāraśarman", "")]


def test_a_list_of_donees() -> None:
    text = (
        "we have given the village to Kandadiśarman of the Kuṇḍina gotra, resident "
        "of Vaṁgipaṟṟu, one share; to Ḻuddaśarman of the Kāśyapa gotra, resident of "
        "Urppuṭūru, one share."
    )
    assert [(n, g, r) for n, g, _, r, _, _ in fields(text)] == [
        ("Kandadiśarman", "Kuṇḍina", "Vaṁgipaṟṟu"),
        ("Ḻuddaśarman", "Kāśyapa", "Urppuṭūru"),
    ]


def test_donees_joined_by_and_share_what_follows() -> None:
    text = "we have given it to Svāmiyaśas and Viṣṇuyaśas of the Vatsa gotra and the Chandoga school."
    assert [(n, g, s) for n, g, s, _, _, _ in fields(text)] == [
        ("Svāmiyaśas", "Vatsa", "Chandoga school"),
        ("Viṣṇuyaśas", "Vatsa", "Chandoga school"),
    ]


def test_an_institution() -> None:
    text = "the village has been donated to the Jain temple Kaṭakābharaṇa."
    assert [d.name for d in donees(text)] == ["Jain temple"]


def test_no_donee_outside_a_sentence_that_grants() -> None:
    assert donees("He was devoted to Maheśvara and dear to Brahmins.") == ()


def test_a_counted_group_of_brahmins() -> None:
    text = "we have given the village to forty Brahmins, residents of Pogganūra."
    assert [(c.count_raw, c.gotra_raw) for c in collectives(text)] == [("forty", "")]
