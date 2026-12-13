from app.currency_utils import parse_rupees


def _split(amount_cents, participants, received):
    """Return each share in paise, updating the leftover-rupee counts in `received`."""
    rupees, paise = divmod(amount_cents, 100)
    base, leftover = divmod(rupees, len(participants))
    shares = dict.fromkeys(participants, base * 100)
    # sorted() is stable, so a tie goes to the earlier name on this expense.
    for person in sorted(participants, key=lambda name: received.get(name, 0))[
        :leftover
    ]:
        shares[person] += 100
        received[person] = received.get(person, 0) + 1
    # Anything under a rupee stays with the earliest name and is not counted.
    shares[participants[0]] += paise
    return shares


def balances_for(expenses, members):
    """Net every expense, in the order recorded."""
    balances = {member: 0 for member in members}
    received = {}
    for expense in expenses:
        amount_cents = parse_rupees(expense["amount"])
        participants = expense["participants"] or list(members)
        balances[expense["payer"]] += amount_cents
        for person, share in _split(amount_cents, participants, received).items():
            balances[person] -= share
    return balances


def settle(expenses, members):
    balances = balances_for(expenses, members)
    # Group order (dict order), so the output matches the order people were listed.
    debtors = [(-amount, name) for name, amount in balances.items() if amount < 0]
    creditors = [(amount, name) for name, amount in balances.items() if amount > 0]
    transfers = []
    i = 0
    j = 0
    while i < len(debtors) and j < len(creditors):
        owed, debtor = debtors[i]
        due, creditor = creditors[j]
        paid = min(owed, due)
        amount = f"{paid // 100}.{paid % 100:02d}"
        transfers.append({"from": debtor, "to": creditor, "amount": amount})
        owed -= paid
        due -= paid
        debtors[i] = (owed, debtor)
        creditors[j] = (due, creditor)
        if owed == 0:
            i += 1
        if due == 0:
            j += 1
    return transfers
