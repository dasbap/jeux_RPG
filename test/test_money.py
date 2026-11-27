import pytest

from jeuxRPG.multiplayer import economy, money


@pytest.mark.parametrize(
    "amount,expected",
    [
        (0, (0, 0, 0)),
        (15, (0, 0, 15)),
        (20, (0, 1, 0)),
        (1999, (0, 99, 19)),
        (2000, (1, 0, 0)),
        (4025, (2, 1, 5)),
    ],
)
def test_currency_uses_twenty_bronze_per_silver_and_one_hundred_silver_per_gold(
    amount, expected
):
    values = money.coins(amount)
    assert (values["gold"], values["silver"], values["bronze"]) == expected


@pytest.mark.parametrize("amount", [-1, 1.5, True])
def test_wallet_refuses_negative_or_fractional_amounts(amount):
    with pytest.raises(ValueError):
        money.coins(amount)


def test_legacy_wallet_keeps_its_purchasing_power():
    party = {"characters": {"p": {}}, "gold": {"p": 4025}}
    economy.migrate(party)
    assert party["gold"]["p"] == 4025
    assert money.label(party["gold"]["p"]) == "2 or · 1 argent · 5 bronze"
