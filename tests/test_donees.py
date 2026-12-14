"""The donee rules, on sentences from the Vengi translations."""

import pytest

from extract.donees import antecedent, collectives, donees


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


def test_a_donee_named_after_his_lineage() -> None:
    text = (
        "This Viṣamasiddhi, the son of His Majesty Jayasiṁha Vallabha, has given to "
        "the grandson of Śaṅkaraśarman, son of Revaśarman, namely Vr̥ddhaśarman, a "
        "resident of Vaṁgipaṟu of the Hārīta gotra."
    )
    assert fields(text) == [
        ("Vr̥ddhaśarman", "Hārīta", "", "Vaṁgipaṟu", "Revaśarman", "Śaṅkaraśarman"),
    ]


def test_brothers_named_after_their_lineage_share_it() -> None:
    text = (
        "we have given it to the grandsons of Mitrayaśas, the sons of Viṣṇuyaśas, "
        "namely to Svāmiyaśas and Viṣṇuyaśas of the Vatsa gotra."
    )
    assert [(n, g, f, gf) for n, g, _, _, f, gf in fields(text)] == [
        ("Svāmiyaśas", "Vatsa", "Viṣṇuyaśas", "Mitrayaśas"),
        ("Viṣṇuyaśas", "Vatsa", "Viṣṇuyaśas", "Mitrayaśas"),
    ]


def test_a_gotra_written_on_the_grandfather_is_the_donees() -> None:
    text = (
        "To the grandson of Devaśarman—a resident of Pasiṇḍipaṟu belonging to the "
        "Taittirīya school and the Bhāradvāja gotra—and son of Droṇamaṇḍa, namely Govindaśarman, who is "
        "familiar with many disciplines, we have given the village."
    )
    assert fields(text) == [
        (
            "Govindaśarman",
            "Bhāradvāja",
            "Taittirīya school",
            "",
            "Droṇamaṇḍa",
            "Devaśarman",
        ),
    ]


def test_a_king_named_after_his_lineage_is_no_donee() -> None:
    text = (
        "the younger brother of Satyāśraya, who gave much—he, namely King "
        "Viṣṇuvardhana, versed in many sciences."
    )
    assert donees(text) == ()


def test_a_gotra_written_closed_up() -> None:
    text = (
        "we have given it to Viṣṇuśarman of the Bhāradvājagotra; to Vikramayyaśarman "
        "of the Vājasaneyi-Kāśyapagotra."
    )
    assert [(n, g) for n, g, _, _, _, _ in fields(text)] == [
        ("Viṣṇuśarman", "Bhāradvāja"),
        ("Vikramayyaśarman", "Vājasaneyi-Kāśyapa"),
    ]


def test_a_donation_made_to_a_list_set_off_by_semicolons() -> None:
    text = (
        "we have made a donation to Brahmins who know the Vedas, namely to "
        "Cimmaśarman, resident of Rāyūru, of the Kauṇḍinya gotra; Jeṣṭhaśarman, "
        "resident of Ruyūru, of the Kāśyapa gotra; and Vennaśarman, resident of "
        "Karañcedu, of the Kauṇḍinya gotra."
    )
    assert [(n, g, r) for n, g, _, r, _, _ in fields(text)] == [
        ("Cimmaśarman", "Kauṇḍinya", "Rāyūru"),
        ("Jeṣṭhaśarman", "Kāśyapa", "Ruyūru"),
        ("Vennaśarman", "Kauṇḍinya", "Karañcedu"),
    ]


def test_a_semicolon_continues_only_a_list_of_donees() -> None:
    text = "He gave much to the poor; Kṛṣṇa, resident of Ayodhyā, was his friend."
    assert donees(text) == ()


def test_the_editors_bracketed_namely() -> None:
    text = (
        "The donation was made to the grandson of Durgaśarman; the son of "
        "Viṣṇuśarman of the Bhāradvāja gotra; [namely,] to Ceṇḍiśarman."
    )
    assert fields(text) == [
        ("Ceṇḍiśarman", "Bhāradvāja", "", "", "Viṣṇuśarman", "Durgaśarman"),
    ]


def test_a_donee_opening_a_sentence_with_his_title() -> None:
    text = (
        "To that Minister [amātya] Cāmyanaśarman, who has mastered the Vedas, we have "
        "given the village. To that Gaṇḍanārāyaṇa I have granted the village."
    )
    assert [d.name for d in donees(text)] == ["Cāmyanaśarman", "Gaṇḍanārāyaṇa"]


def test_a_list_of_shares_one_sentence_each() -> None:
    text = (
        "And thus follow the recipients. To Yajñaśarman, resident of majestic "
        "Vaṁgipaṟu, three shares.; To the Kramavid Doṇeya of the Gautama gotra, one "
        "share.; to the Dvivedin Revama of the Cikita gotra, two shares."
    )
    assert [(n, g) for n, g, _, _, _, _ in fields(text)] == [
        ("Yajñaśarman", ""),
        ("Doṇeya", "Gautama"),
        ("Revama", "Cikita"),
    ]


def test_an_editors_note_on_a_word_is_no_donee() -> None:
    text = (
        "we have presented the village to Revaśarman, two shares; the word, one "
        "believes, is equivalent to Sanskrit vāstavya; to Kappaśarman, one share."
    )
    assert [d.name for d in donees(text)] == ["Revaśarman", "Kappaśarman"]


def test_a_residence_written_on_an_ancestor_is_not_the_donees() -> None:
    text = (
        "we have given the village to Dhruvaśarman, son of Dociśarman, grandson of "
        "Dhruvaśarman of the Kāśyapa gotra and a resident of Asanapura."
    )
    assert fields(text) == [
        ("Dhruvaśarman", "Kāśyapa", "", "", "Dociśarman", "Dhruvaśarman"),
    ]


def test_the_fathers_father_written_in_turn() -> None:
    text = (
        "we have given it to Sīmaśarman, the son of Svāmiśarman who in turn is the "
        "son of, and as meritorious as, Devaśarman of the Gārgya gotra; to "
        "Mātr̥śarman, the son of Mātr̥śarman who was in turn son of Durganandiśarman."
    )
    assert [(n, f, gf) for n, _, _, _, f, gf in fields(text)] == [
        ("Sīmaśarman", "Svāmiśarman", "Devaśarman"),
        ("Mātr̥śarman", "Mātr̥śarman", "Durganandiśarman"),
    ]


def test_names_keep_their_words_as_written() -> None:
    text = (
        "we have given the village to the Master [bhaṭṭāraka] Devaṣarman, son of "
        "the Reverend Bhaṭṭa Kumāraśarman, grandson of the talented Āḍiśarman."
    )
    assert [
        (d.name, d.name_raw, d.father, d.father_raw, d.grandfather_raw)
        for d in donees(text)
    ] == [
        (
            "Devaṣarman",
            "the Master [bhaṭṭāraka] Devaṣarman",
            "Kumāraśarman",
            "the Reverend Bhaṭṭa Kumāraśarman",
            "the talented Āḍiśarman",
        ),
    ]


def test_a_donee_named_again_after_his_lineage_is_one_donee() -> None:
    text = (
        "we have given the village to Maṇḍaśarman, who is the grandson of "
        "Agniśarman of the Vatsa gotra and the son of the talented Āḍiśarman—to "
        "this Maṇḍaśarman who is devoted to his lord."
    )
    assert fields(text) == [
        ("Maṇḍaśarman", "Vatsa", "", "", "Āḍiśarman", "Agniśarman"),
    ]


def test_two_donees_of_one_name_in_a_list_stay_two() -> None:
    text = (
        "we have given it to Droṇaśarman of the Kāśyapa gotra, one share; to "
        "Droṇaśarman of the Kauṇḍinya gotra, one share."
    )
    assert [(n, g) for n, g, _, _, _, _ in fields(text)] == [
        ("Droṇaśarman", "Kāśyapa"),
        ("Droṇaśarman", "Kauṇḍinya"),
    ]


def test_a_vedic_branch_before_the_name_is_not_the_name() -> None:
    text = "I have donated land to the Vājasaneyin Goḷaśarman, son of Nāgaśarman."
    assert [(d.name, d.name_raw) for d in donees(text)] == [
        ("Goḷaśarman", "the Vājasaneyin Goḷaśarman"),
    ]


def test_a_donee_named_by_his_kinship_to_the_one_before() -> None:
    text = (
        "I have donated land to Goḷaśarman of the Kauṇḍinya gotra, as well as to "
        "his sister’s husband Vinayaśarman of the Bhāradvāja gotra; to "
        "Mahāsenaśarman, twenty shares;; to the latter’s dear younger brother "
        "Dāmaśarman, twenty; to their sister’s son, Viṣṇuśarman of the Gaviṣmi gotra."
    )
    assert [(d.name, d.relation, d.gotra_raw) for d in donees(text)] == [
        ("Goḷaśarman", "", "Kauṇḍinya"),
        ("Vinayaśarman", "sister’s husband", "Bhāradvāja"),
        ("Mahāsenaśarman", "", ""),
        ("Dāmaśarman", "dear younger brother", ""),
        ("Viṣṇuśarman", "sister’s son", "Gaviṣmi"),
    ]


def test_a_king_born_to_his_mother_is_no_donee() -> None:
    text = (
        "the queen went to a settlement, and there gave birth to her son Viṣṇuvardhana."
    )
    assert donees(text) == ()


def test_a_lord_is_no_kin() -> None:
    text = "we have given it to Maṇḍaśarman, devoted to his lord Maṅgi Yuvarāja."
    assert [d.name for d in donees(text)] == ["Maṇḍaśarman"]


def test_presented_is_a_grant() -> None:
    text = (
        "we have presented the field named Mālakeriya, to the grandson of "
        "Rudraśarman, the son of Puṣpaśarman, namely to Ādityaśarman of the "
        "Gautama gotra."
    )
    assert fields(text) == [
        ("Ādityaśarman", "Gautama", "", "", "Puṣpaśarman", "Rudraśarman"),
    ]


def test_a_class_of_brahmins_is_no_donee() -> None:
    text = (
        "He was like a mother to ascetics, as well as to clever Brahmin pupils "
        "[vaṭu], and presented gifts."
    )
    assert donees(text) == ()


def test_a_donee_called_the_one_named() -> None:
    text = (
        "To that one named Kucena, for his staunchness, we have granted land. Let "
        "it be known that to this one with the excellent name Kuppanayya, grandson "
        "of Kalivarma and son of Makariyarāja, we have given the village. We have "
        "given it to the woman known as Callavā, who knows music."
    )
    assert [(d.name, d.father, d.grandfather) for d in donees(text)] == [
        ("Kucena", "", ""),
        ("Kuppanayya", "Makariyarāja", "Kalivarma"),
        ("Callavā", "", ""),
    ]


def test_a_donee_named_after_his_epithet() -> None:
    text = (
        "Ammarāja has given to a borderland soldier [velā-bhaṭa] of Prince "
        "[yuvarāja] Ballaladeva, Boddiya by name, the son of the lady called "
        "Pammavā, the Nomi field. To wit: to the grandson of Śivakumāra Bhaṭṭa, the "
        "son of Rāmadeva, namely to the one renowned as "
        "Samasta-Bhuvanāśraya-Brahma-Mahārāja, Aṁkaya by name, of the Bhāradvāja "
        "gotra, we have given the village."
    )
    assert [
        (d.name, d.father, d.grandfather_raw, d.gotra_raw) for d in donees(text)
    ] == [
        ("Boddiya", "", "", ""),
        ("Aṁkaya", "Rāmadeva", "Śivakumāra Bhaṭṭa", "Bhāradvāja"),
    ]


@pytest.mark.parametrize(
    ("praise", "name"),
    [
        ("He had a son, this one named Paṇḍiya, who is pure. ", "Paṇḍiya"),
        ("The son of this abode of virtue is named Vajra. ", "Vajra"),
        ("His son in turn is the krama reciter Reverend Viddamayya. ", "Viddamayya"),
        (
            "His son is a servant of the king whose epithet is Kaliyartti. Foes are "
            "terrified to see this Bhaṇḍanāditya appear. ",
            "Bhaṇḍanāditya",
        ),
    ],
)
def test_to_him_refers_to_the_last_man_the_praise_introduces(
    praise: str, name: str
) -> None:
    text = praise + "To him we have granted the village."
    found = antecedent(text, text.index("To him"))
    assert found is not None and found[0] == name


def test_a_simile_is_no_antecedent() -> None:
    text = (
        "The son of these two, as the Sun is the son of Aditi, is the bright and "
        "most venerable Cīḍamārya. To him we have given the village."
    )
    assert antecedent(text, text.index("To him")) is None
