"""The charter-level rules, on phrases from the Vengi translations."""

import pytest

from extract.charter import donee_key, rows, tax_status
from extract.dharma_tei import Edition, Paragraph


@pytest.mark.parametrize(
    "text",
    [
        "converted into a rent-free holding [agrahāra] by a remission of all taxes",
        "by a remission of all burdens, to the grandson of",
        "with an exemption from all taxes, the donation being sanctified",
        "As a part of this grant exempted from all taxes, there is",
        "has been given, rendered exempt of all taxes and together",
        "to be exempt [viśuddha] from all revenue-taking [ādāna]",
        "together with its hamlets [upagrāma] and free of taxes",
        "of the winter solstice, rendered fee of all taxes, the donation",
        "with all exemptions, as a rent-free holding [agrahāra]",
    ],
)
def test_wordings_of_a_remission_of_all_taxes(text: str) -> None:
    assert tax_status(text) == "exempt"


def test_other_exemptions_are_no_remission() -> None:
    text = (
        "exempt from fear, free from disease; with an exemption from all interference"
    )
    assert tax_status(text) == ""


@pytest.mark.parametrize(
    ("name_raw", "key"),
    [
        ("the Vājasaneyin Goḷaśarman", "Vājasaneyin Goḷaśarman"),
        ("the Master [bhaṭṭāraka] Devaṣarman", "Master [bhaṭṭāraka] Devaṣarman"),
        ("that Minister [amātya] Cāmyanaśarman", "Minister [amātya] Cāmyanaśarman"),
        ("Vinayaśarman", "Vinayaśarman"),
    ],
)
def test_a_donees_key_keeps_his_titles_as_written(name_raw: str, key: str) -> None:
    assert donee_key(name_raw) == key


def edition(*texts: str) -> Edition:
    return Edition(
        file="x.xml",
        title="",
        licence="",
        translation=tuple(Paragraph(lines=f"{i}", text=t) for i, t in enumerate(texts)),
    )


def test_to_him_gives_a_marked_donee_named_in_the_praise() -> None:
    x = rows(
        "INSX",
        edition(
            "He had a son, this one named Paṇḍiya, who is pure.",
            "To this man we have given the village named Kuḍivāḍa.",
        ),
        ("", ""),
    )
    assert [(d.name, d.locus, d.rule) for d in x.donees] == [
        ("Paṇḍiya", "translation 0", "donee-anaphora"),
    ]


def test_to_him_is_not_resolved_where_a_donee_is_read() -> None:
    x = rows(
        "INSX",
        edition(
            "He had a son, this one named Paṇḍiya.",
            "To him and to Viṣṇuśarman we have given the village named Kuḍivāḍa.",
        ),
        ("", ""),
    )
    assert [(d.name, d.rule) for d in x.donees] == [("Viṣṇuśarman", "donee")]


def land(*texts: str) -> tuple[str, str, str]:
    x = rows("INSX", edition(*texts), ("", ""))
    a = {r.att_id: r.name_raw for r in x.attestations}
    g = x.grants[0] if x.grants else None
    return (a.get(g.land_att_id, ""), g.object_granted, g.rule) if g else ("", "", "")


def test_this_village_is_the_village_the_charter_addresses() -> None:
    assert land(
        "He commands the householders who reside in the village named Senavurabu "
        "as follows. To Viṣṇuśarman, a resident of the village Ceṟupūra, we have "
        "given this village, exempt from all taxes."
    ) == ("Senavurabu", "village", "land-anaphora")


def test_a_field_of_this_village_lies_in_the_village_addressed() -> None:
    assert land(
        "He commands those who reside in the village named Pasapubaṟṟu as follows. "
        "We have given a field in the eastern direction of this village to "
        "Keśavaśarman."
    ) == ("Pasapubaṟṟu", "field", "land-anaphora")


def test_an_office_of_this_village_is_no_land() -> None:
    assert land(
        "Those who reside in the village named Kalucuṁbaṟṟu. The headmanship of "
        "this village has been granted to Kusumāyudha."
    ) == ("", "", "")
