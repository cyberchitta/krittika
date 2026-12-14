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


def test_bare_names_after_a_direction() -> None:
    text = (
        "Its bordering villages are as follows. To the east, Krāpa. To the west "
        "and to the north, Kḻocce and Ḍoḍu. Tot he north, Īṁpaṟṟu. To the south, "
        "the border is Koṇṭhama."
    )
    assert table(text) == [
        ("Krāpa", "boundary-bare", "boundary", ""),
        ("Kḻocce", "boundary-bare", "boundary", ""),
        ("Ḍoḍu", "boundary-bare", "boundary", ""),
        ("Īṁpaṟṟu", "boundary-bare", "boundary", ""),
        ("Koṇṭhama", "boundary-bare", "boundary", ""),
    ]


def test_named_water_and_fields_keep_every_word() -> None:
    text = (
        "To the east and south, the Viḷaṭṭura Kuṭi field. To the west, the pond "
        "named Goḻāva. On the northwest, the Enu pond [guṇṭa]."
    )
    assert table(text) == [
        ("Viḷaṭṭura Kuṭi", "field-after", "boundary", ""),
        ("Goḻāva", "water-named", "boundary", ""),
        ("Enu", "water-after", "boundary", ""),
    ]


def test_the_fields_of_a_neighbouring_village() -> None:
    text = (
        "To the east, a mound [dūba] in the centre of the Yisupakaṭṭala tank "
        "[ceṟuvu] at the verge of the fields of [the village] Maṇḍayūru. To the "
        "southeast, the triple junction at the borders of the fields [bola-garusu] "
        "of this settlement, Billemapeddapūṇḍi and Nerapula."
    )
    assert [(n, rule, role) for n, rule, role, _ in table(text)] == [
        ("Yisupakaṭṭala", "water-after", "boundary"),
        ("Maṇḍayūru", "the-village", "boundary"),
        ("Billemapeddapūṇḍi", "fields-of", "boundary"),
        ("Nerapula", "fields-of", "boundary"),
    ]


def test_a_bank_or_a_sentence_opener_is_no_boundary() -> None:
    text = (
        "to Svāmiśarman, a resident of Intrapura, on the northern bank of the "
        "[river] Kr̥ṣṇa-biṇṇā. A field demarcated with these four boundaries."
    )
    assert [(n, role) for n, _, role, _ in table(text)] == [
        ("Intrapura", "residence"),
        ("Kr̥ṣṇa-biṇṇā", "river"),
    ]


def test_neighbours_named_by_roads_junctures_and_rivers() -> None:
    text = (
        "To the east, the river named Kaḷḷeṟu. To the west, it is up to the border "
        "between Mroṁgu and Ṟāyi. To the southeast, the triple boundary juncture of "
        "Mrontukaṟṟu, Bālūru and Raṇastipūṇḍi. To the east of the road to Nidubaṁṟu. "
        "To the south of the Brahmin field in Revadistana."
    )
    assert [(n, rule, role) for n, rule, role, _ in table(text)] == [
        ("Kaḷḷeṟu", "river-named", "river"),
        ("Mroṁgu", "between", "boundary"),
        ("Ṟāyi", "between", "boundary"),
        ("Mrontukaṟṟu", "fields-of", "boundary"),
        ("Bālūru", "fields-of", "boundary"),
        ("Raṇastipūṇḍi", "fields-of", "boundary"),
        ("Nidubaṁṟu", "road-to", "boundary"),
        ("Revadistana", "field-in", "boundary"),
    ]


def test_a_village_that_locates_a_given_field_was_not_itself_given() -> None:
    text = (
        "This King Sarvalokāśraya has given a padanta field in the southern "
        "direction of the village Nutulapaṟu in Karma country [rāṣṭra]. We have given "
        "a field of an extent [sufficient] for sowing ten kaṇḍikas of paddy seed at "
        "the village named Magāvaḍu. We have given, at the village named "
        "Koṇḍakaḻipḻola in Nātavāḍi district [viṣaya], in the southeastern direction "
        "of the village—To the east, the border is a stone."
    )
    assert [(n, role) for n, _, role, _ in table(text)] == [
        ("Nutulapaṟu", "grant locality"),
        ("Karma", "administrative unit"),
        ("Magāvaḍu", "grant locality"),
        ("Koṇḍakaḻipḻola", "grant locality"),
        ("Nātavāḍi", "administrative unit"),
    ]


def test_neighbours_and_residences_in_a_field_grant_keep_their_roles() -> None:
    text = (
        "a field [sufficient] for sowing twelve khaṇḍikās—to the south is the border "
        "of the village named Kṟoyuru—has been given by us to Vāmanaśarman, a "
        "resident of the village Kallūru."
    )
    assert [(n, role) for n, _, role, _ in table(text)] == [
        ("Kṟoyuru", "boundary"),
        ("Kallūru", "residence"),
    ]


def test_a_village_given_whole_is_still_granted() -> None:
    text = (
        "we have given the village named Puloṁbūra, converted into a rent-free holding."
    )
    assert [(n, role) for n, _, role, _ in table(text)] == [("Puloṁbūra", "granted")]


def test_a_field_to_the_south_of_a_village_lies_beside_it() -> None:
    text = (
        "has given the Nomi field located to the south of the village named "
        "Pāṁbaṟṟu, and the Bhariya field to the east of the village."
    )
    assert [(n, role) for n, _, role, _ in table(text)] == [
        ("Nomi", "granted"),
        ("Pāṁbaṟṟu", "grant locality"),
        ("Bhariya", "granted"),
    ]


def test_the_place_the_charter_is_issued_from() -> None:
    text = (
        "Greetings from the residence at majestic Asanapura. From the majestic "
        "encampment at Vijayavāṭa. Greetings from the majestic Udayapura of victory. "
        "while stationed at Kurumarathyā,, While residing at the court in majestic "
        "Kallūra, From Parikṣit, Janamejaya. Greetings from the victorious army camp."
    )
    assert [(n, role) for n, _, role, _ in table(text)] == [
        ("Asanapura", "place of issue"),
        ("Vijayavāṭa", "place of issue"),
        ("Udayapura", "place of issue"),
        ("Kurumarathyā", "place of issue"),
        ("Kallūra", "place of issue"),
    ]


def test_a_district_written_before_the_village_contains_it() -> None:
    text = (
        "In the Pḻolnāṇḍu district [viṣaya], at the village named Jaḷayūru. "
        "In the district [viṣaya] Kanṟeṟuvāṭi there is a village named Vleṇṭūra. "
        "At the village of Kākaṇḍipaṟṟu in Aṣṭami district [viṣaya], the field."
    )
    assert [(n, c) for n, _, _, c in table(text)] == [
        ("Pḻolnāṇḍu", ""),
        ("Jaḷayūru", "Pḻolnāṇḍu district [viṣaya]"),
        ("Kanṟeṟuvāṭi", ""),
        ("Vleṇṭūra", "district [viṣaya] Kanṟeṟuvāṭi"),
        ("Kākaṇḍipaṟṟu", "Aṣṭami district [viṣaya]"),
        ("Aṣṭami", ""),
    ]


def test_a_unit_named_after_its_word_contains_the_village() -> None:
    text = (
        "the village Cendaṟura in [the district] Kammarāṣṭra; the village Kāṭlapaṟṟu "
        "in the district [viṣaya] called the Veṅgī-thousand; the village Koṇeki in "
        "Paḷḷi country [rāṣṭra]; the village called by the name Musinikuṇḍa in the "
        "prosperous Toṁka-Nātavāḍi district [viṣaya]; the village named Niḍubaṟu "
        "[which lies] in [the district] Gaṇḍeṟuvāḍi."
    )
    assert [(n, r, c) for n, _, r, c in table(text)] == [
        ("Cendaṟura", "", "[the district] Kammarāṣṭra"),
        ("Kammarāṣṭra", "administrative unit", ""),
        ("Kāṭlapaṟṟu", "", "district [viṣaya] called the Veṅgī-thousand"),
        ("Veṅgī-thousand", "administrative unit", ""),
        ("Koṇeki", "", "Paḷḷi country [rāṣṭra]"),
        ("Paḷḷi", "administrative unit", ""),
        ("Musinikuṇḍa", "", "Toṁka-Nātavāḍi district [viṣaya]"),
        ("Toṁka-Nātavāḍi", "administrative unit", ""),
        ("Niḍubaṟu", "", "[the district] Gaṇḍeṟuvāḍi"),
        ("Gaṇḍeṟuvāḍi", "administrative unit", ""),
    ]


def test_the_country_of_a_eulogy_is_not_read() -> None:
    assert table("he protected the country of Veṅgī") == []


def test_householders_of_a_district_named_in_two_words_reside_nowhere() -> None:
    text = (
        "the householders who reside in Northern Kaṇḍerṟvāḍi district [viṣaya]; "
        "the overseers who reside in the village named Ḻūḷā"
    )
    assert [(n, role) for n, _, role, _ in table(text)] == [
        ("Kaṇḍerṟvāḍi", "administrative unit"),
        ("Ḻūḷā", "residence"),
    ]


def test_the_village_a_given_hamlet_belongs_to_was_not_itself_given() -> None:
    text = (
        "The hamlet named Beṭipūṇḍi of the village Prāndoṟu in your district "
        "comprises a part of this donation, granted, along with the dues."
    )
    assert [(n, role) for n, _, role, _ in table(text)] == [
        ("Beṭipūṇḍi", "granted"),
        ("Prāndoṟu", "grant locality"),
    ]


def test_presented_is_a_grant() -> None:
    text = "we have presented the village named Reyūru in the Karmarāṣṭra district."
    assert [(n, role) for n, _, role, _ in table(text)][0] == ("Reyūru", "granted")
