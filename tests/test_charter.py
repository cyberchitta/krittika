"""The charter-level rules, on phrases from the Vengi translations."""

import pytest

from extract.charter import donee_key, tax_status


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
