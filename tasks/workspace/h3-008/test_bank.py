import pytest
from bank import deposit, withdraw, transfer


def test_deposit_withdraw():
    assert deposit(100, 20) == 120
    assert withdraw(100, 30) == 70
    with pytest.raises(ValueError):
        withdraw(10, 20)


def test_transfer_atomic():
    accounts = {"a": 50, "b": 0}
    with pytest.raises(ValueError):
        transfer(accounts, "a", "b", 60)
    assert accounts == {"a": 50, "b": 0}
    transfer(accounts, "a", "b", 30)
    assert accounts == {"a": 20, "b": 30}
