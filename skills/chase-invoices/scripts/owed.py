"""Who owes me money, how late is it, and who should I chase first?"""
import argparse
from datetime import timedelta

import books

CUSTOMER = ("customer", "client", "contact", "contact name", "customer name", "name", "company", "bill to")
NUMBER = ("invoice", "invoice number", "invoice no", "number", "invoice #", "inv", "reference")
ISSUED = ("issued", "invoice date", "date", "issue date", "date issued")
DUE = ("due", "due date", "payment due", "date due")
TOTAL = ("amount", "total", "invoice total", "gross", "amount due", "value")
PAID = ("paid", "amount paid", "payments")
OWED = ("outstanding", "balance", "amount outstanding", "open balance", "balance due")
CLOSED = {"paid", "void", "voided", "draft", "deleted", "cancelled", "canceled", "written off"}
STEPS = ((1, 14, "Friendly nudge"), (15, 30, "Clear reminder"), (31, 60, "Phone them, then confirm by email"), (61, 10 ** 6, "Final reminder, and decide what happens next"))


def step_for(late):
    return next((name for low, high, name in STEPS if low <= late <= high), "Not due yet")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--invoices", required=True, help="CSV with customer, invoice, due date and amount")
    parser.add_argument("--terms", type=int, help="days to pay, when there's only an invoice date")
    parser.add_argument("--today", help="YYYY-MM-DD")
    parser.add_argument("--dates", choices=("dmy", "mdy"))
    args = parser.parse_args()
    today = books.read_day(args.today)
    rows = books.read_table(args.invoices, (CUSTOMER, TOTAL + OWED, DUE + ISSUED))
    rows = [row for row in rows if row.get("status", "").lower() not in CLOSED and books.pick(row, CUSTOMER)]
    has_due = any(books.pick(row, DUE) for row in rows)
    if rows and not has_due and args.terms is None:
        books.stop("There's no due date column. Ask how many days customers get to pay, then add --terms.")
    open_invoices, credits, symbol = [], books.ZERO, ""
    texts = [books.pick(row, DUE) if has_due else books.pick(row, ISSUED) for row in rows]
    missing = [books.pick(row, NUMBER, "?") for row, text in zip(rows, texts) if not text]
    if missing:
        books.stop("No date on invoice %s." % ", ".join(missing[:5]))
    for row, due in zip(rows, books.read_dates(texts, args.dates) if rows else []):
        owed = books.money(books.pick(row, OWED)) if books.pick(row, OWED) else books.money(books.pick(row, TOTAL, "0")) - books.money(books.pick(row, PAID, "0"))
        symbol = symbol or books.symbol_in(*row.values())
        if owed < 0:
            credits -= owed
        if owed <= 0:
            continue
        due = due if has_due else due + timedelta(days=args.terms)
        open_invoices.append((books.pick(row, CUSTOMER), books.pick(row, NUMBER, "no number"), due, owed, (today - due).days))
    if not open_invoices:
        books.finish("# Who owes you", "", "**Nobody.** Every invoice in the file is paid.")
        return
    total = sum(item[3] for item in open_invoices)
    late = [item for item in open_invoices if item[4] > 0]
    late_total = sum((item[3] for item in late), books.ZERO)
    customers = {}
    for name, number, due, owed, days in late:
        customers.setdefault(name.casefold(), []).append((name, number, due, owed, days))
    order = sorted(customers.values(), key=lambda items: (-sum(i[3] for i in items), -max(i[4] for i in items)))
    bands = (("Not due yet", -10 ** 6, 0), ("1 to 30 days late", 1, 30), ("31 to 60 days late", 31, 60), ("61 to 90 days late", 61, 90), ("Over 90 days late", 91, 10 ** 6))
    lines = ["# Who owes you", "", "**%s owed, %s of it late.**" % (books.show(total, symbol), books.show(late_total, symbol)), "",
             books.table(("", "Invoices", "Amount"), [(name, sum(1 for i in open_invoices if low <= i[4] <= high), books.show(sum((i[3] for i in open_invoices if low <= i[4] <= high), books.ZERO), symbol)) for name, low, high in bands], (1, 2))]
    if order:
        lines += ["", "## Chase in this order", "", books.table(("", "Customer", "Late", "Oldest", "Invoices", "Next step"), [
            (n, items[0][0], books.show(sum(i[3] for i in items), symbol, True), "%d days" % max(i[4] for i in items), ", ".join("%s (%s, due %s)" % (i[1], books.show(i[3], symbol, True), books.day(i[2])) for i in sorted(items, key=lambda i: i[2])), step_for(max(i[4] for i in items)))
            for n, items in enumerate(order, 1)], (2,))]
    soon = sorted((item for item in open_invoices if -7 <= item[4] <= 0), key=lambda item: item[2])
    if soon:
        lines += ["", "**Due in the next 7 days:** " + "; ".join("%s %s (%s)" % (i[0], books.show(i[3], symbol), books.day(i[2])) for i in soon)]
    if credits:
        lines += ["", "There's also %s of credit owed to customers in the file. It hasn't been taken off the totals." % books.show(credits, symbol)]
    lines += ["", "As of %s." % books.day(today)]
    books.finish(*lines)


if __name__ == "__main__":
    main()
