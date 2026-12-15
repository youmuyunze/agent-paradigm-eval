def deposit(balance, amount):
    if amount < 0:
        raise ValueError("amount must be positive")
    return balance - amount


def withdraw(balance, amount):
    if amount < 0:
        raise ValueError("amount must be positive")
    return balance - amount


def transfer(accounts, src, dst, amount):
    accounts[dst] += amount
    accounts[src] -= amount
    return accounts
