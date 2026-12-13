from app.currency_utils import parse_rupees


def balances_for(expenses, members):
    balances = {member: 0 for member in members}
    for expense in expenses:
        amount_cents = parse_rupees(expense["amount"])
        participants = expense["participants"] or list(members)

        whole_rupees, extra_cents = divmod(amount_cents, 100)
        base_rupees, leftover_rupees = divmod(whole_rupees, len(participants))
        base_cents, leftover_cents = divmod(extra_cents, len(participants))

        balances[expense["payer"]] += amount_cents
        for index, person in enumerate(participants):
            share_cents = ((base_rupees + (1 if index < leftover_rupees else 0)) * 100
                           + base_cents + (1 if index < leftover_cents else 0))
            balances[person] -= share_cents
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
