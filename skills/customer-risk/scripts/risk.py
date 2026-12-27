"""What if my biggest customer left? Who your income leans on, and how long you'd last without them."""
import argparse
from datetime import timedelta
from decimal import Decimal

import books

CUSTOMER = ("customer", "client", "contact", "contact name", "customer name", "company")
DAYS_IN_MONTH = Decimal("30.4375")


def lasts(cash, change, today):
    if change >= 0:
        return "cash wouldn't fall"
    if cash <= 0:
        return "no cash left now"
    months = cash / -change
    return "%s months, to about %s" % (books.one_place(months), books.day(today + timedelta(days=int(min(months * DAYS_IN_MONTH, Decimal(36500))))))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bank", help="bank export (CSV)")
    parser.add_argument("--sales", help="CSV with customer, date and amount, if you have one")
    parser.add_argument("--cash", help="money in the bank today")
    parser.add_argument("--money-out", help="usual money out per month (needed with --sales)")
    parser.add_argument("--months", type=int, default=3, help="full months to look at (default 3, use 12 if sales are seasonal)")
    parser.add_argument("--exclude", action="append", default=[], help="leave out rows containing this text, such as a loan or a transfer")
    parser.add_argument("--today", help="YYYY-MM-DD")
    parser.add_argument("--dates", choices=("dmy", "mdy"))
    args = parser.parse_args()
    if bool(args.bank) == bool(args.sales):
        books.stop("Give me one of --bank or --sales.")
    if args.months < 1:
        books.stop("--months must be 1 or more.")
    today = books.read_day(args.today)
    cash = books.money(args.cash) if args.cash is not None else None
    if args.bank:
        bank = books.read_bank(args.bank, args.dates, args.exclude)
        rows, symbol = [(w, books.tidy_name(t), a) for w, t, a in bank.rows], bank.symbol
        cash = bank.balance if cash is None else cash
    else:
        raw = [row for row in books.read_table(args.sales, (CUSTOMER, books.DATE, books.AMOUNT)) if books.pick(row, books.DATE)]
        skip = [word.lower() for word in args.exclude]
        raw = [row for row in raw if not any(word in books.pick(row, CUSTOMER).lower() for word in skip)]
        dates = books.read_dates([books.pick(row, books.DATE) for row in raw], args.dates)
        rows = sorted((w, books.pick(r, CUSTOMER, "(no name)"), books.money(books.pick(r, books.AMOUNT, "0"))) for w, r in zip(dates, raw))
        symbol = books.symbol_in(*(books.pick(row, books.AMOUNT) for row in raw))
    symbol = symbol or books.symbol_in(args.cash, args.money_out)
    months = books.full_months(rows, today, args.months)
    if not months:
        books.stop("The file doesn't cover one full month yet.")
    window = [row for row in rows if months[0] <= row[0] <= books.month_end(months[-1])]
    income = {}
    for _, name, amount in window:
        if amount > 0:
            income[name] = income.get(name, books.ZERO) + amount
    total = sum(income.values(), books.ZERO)
    if not total:
        books.stop("There's no money coming in during those months.")
    ranked = sorted(income.items(), key=lambda item: -item[1])
    count = Decimal(len(months))
    out = books.money(args.money_out) if args.money_out else (-sum((a for _, _, a in window if a < 0), books.ZERO) / count if args.bank else None)
    top_name, top_amount = ranked[0]
    share = top_amount / total
    size = "That's a lot to rest on one customer." if share >= Decimal("0.4") else "That's worth watching." if share >= Decimal("0.2") else "Your income is well spread."
    lines = ["# What if my biggest customer left?", "", "**%s is %s of your income.** %s" % (top_name, books.percent(top_amount, total), size), "",
             books.table(("Customer", "A month", "Share"), [(n, books.show(a / count, symbol), books.percent(a, total)) for n, a in ranked[:8]] + ([("Everyone else (%d)" % len(ranked[8:]), books.show(sum(a for _, a in ranked[8:]) / count, symbol), books.percent(sum(a for _, a in ranked[8:]), total))] if len(ranked) > 8 else []), (1, 2))]
    if cash is not None and out is not None:
        change = total / count - out
        lines += ["", "## How long the cash lasts", "", books.table(("", "Change a month", "Lasts"), [
            ("As things are", books.show(change, symbol), lasts(cash, change, today)),
            ("If %s left" % top_name, books.show(change - top_amount / count, symbol), lasts(cash, change - top_amount / count, today)),
        ], (1,)), "", "Starts with %s in the bank and assumes costs stay the same." % books.show(cash, symbol)]
    else:
        lines += ["", "Add --cash and --money-out to see how long you'd last without them."]
    lines += ["", "Covers %s to %s." % (months[0].strftime("%b %Y"), months[-1].strftime("%b %Y"))]
    books.finish(*lines)


if __name__ == "__main__":
    main()
