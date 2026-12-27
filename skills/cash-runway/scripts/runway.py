"""How long until the money runs out? Works from a bank export, or from three numbers."""
import argparse
from datetime import timedelta
from decimal import Decimal, ROUND_CEILING

import books

DAYS_IN_MONTH = Decimal("30.4375")


def runway(cash, money_in, money_out, today):
    """(months left, date it runs out). (None, None) when cash isn't falling."""
    burn = money_out - money_in
    if burn <= 0:
        return None, None
    if cash <= 0:
        return Decimal("0"), today
    months = cash / burn
    days = int(min(months * DAYS_IN_MONTH, Decimal(36500)))
    return months, today + timedelta(days=days)


def gap_for(cash, money_in, money_out, target):
    """How much better each month has to be for the cash to last `target` months."""
    gap = (money_out - money_in) - cash / Decimal(target)
    return max(gap, books.ZERO).to_integral_value(rounding=ROUND_CEILING)


def one_offs(rows, money_out):
    """Big payments, in or out, from names that appear once. These can skew the average."""
    seen = {}
    for row in rows:
        seen.setdefault((books.tidy_name(row[1]), row[2] > 0), []).append(row)
    single = [found[0] for found in seen.values() if len(found) == 1 and abs(found[0][2]) >= money_out / 20]
    return sorted(single, key=lambda row: -abs(row[2]))[:4]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bank", help="bank export (CSV)")
    parser.add_argument("--cash", help="money in the bank today; read from the balance column if left out")
    parser.add_argument("--money-in", help="usual money in per month")
    parser.add_argument("--money-out", help="usual money out per month")
    parser.add_argument("--months", type=int, default=3, help="full months to average (default 3)")
    parser.add_argument("--target", type=int, default=12, help="months you want the cash to last (default 12)")
    parser.add_argument("--exclude", action="append", default=[], help="leave out rows containing this text, such as a one-off or a transfer")
    parser.add_argument("--today", help="YYYY-MM-DD")
    parser.add_argument("--dates", choices=("dmy", "mdy"))
    args = parser.parse_args()
    if args.months < 1 or args.target < 1:
        books.stop("--months and --target must be 1 or more.")
    today = books.read_day(args.today)
    symbol = books.symbol_in(args.cash, args.money_in, args.money_out)
    detail = biggest = None

    if args.bank:
        bank = books.read_bank(args.bank, args.dates, args.exclude)
        symbol = symbol or bank.symbol
        months = books.full_months(bank.rows, today, args.months)
        if not months:
            books.stop("The export doesn't cover one full month yet. Export at least three months.")
        rows = []
        window = [row for row in bank.rows if months[0] <= row[0] <= books.month_end(months[-1])]
        for month in months:
            inside = [amount for when, _, amount in window if books.month_start(when) == month]
            rows.append((month, sum((a for a in inside if a > 0), books.ZERO), -sum((a for a in inside if a < 0), books.ZERO)))
        money_in = sum(row[1] for row in rows) / len(rows)
        money_out = sum(row[2] for row in rows) / len(rows)
        if args.cash is None and bank.balance is None:
            books.stop("The export has no balance column. Add --cash with what's in the bank today.")
        cash = books.money(args.cash) if args.cash is not None else bank.balance
        detail = books.table(("Month", "In", "Out", "Change"), [(m.strftime("%b %Y"), books.show(i, symbol), books.show(o, symbol), books.show(i - o, symbol)) for m, i, o in rows], (1, 2, 3))
        single = one_offs(window, money_out)
        if single:
            biggest = "**Only happened once in those months:** " + "; ".join("%s %s, %s (%s)" % (books.show(abs(a), symbol), "in" if a > 0 else "out", t, books.day(w)) for w, t, a in single) + ". If one won't happen again, leave it out with --exclude."
        basis = "average of %d full month%s, %s to %s" % (len(rows), "" if len(rows) == 1 else "s", rows[0][0].strftime("%b %Y"), rows[-1][0].strftime("%b %Y"))
    else:
        if None in (args.cash, args.money_in, args.money_out):
            books.stop("Give me --bank, or all three of --cash, --money-in and --money-out.")
        cash, money_in, money_out = (books.money(v) for v in (args.cash, args.money_in, args.money_out))
        if money_in < 0 or money_out < 0:
            books.stop("--money-in and --money-out are both plain amounts, without a minus.")
        basis = "the numbers you gave"

    months_left, ends = runway(cash, money_in, money_out, today)
    none_left, none_ends = runway(cash, books.ZERO, money_out, today)
    headline = "**Your cash isn't falling.** You bring in %s a month more than you spend." % books.show(money_in - money_out, symbol) if months_left is None else "**%s months left**, to about %s." % (books.one_place(months_left), books.day(ends))
    lines = ["# Cash runway", "", headline, "", books.table(("", "Amount"), [
        ("In the bank", books.show(cash, symbol)),
        ("Money in, a month", books.show(money_in, symbol)),
        ("Money out, a month", books.show(money_out, symbol)),
        ("Change, a month", books.show(money_in - money_out, symbol)),
        ("If nobody paid you", "%s months, to %s" % (books.one_place(none_left), books.day(none_ends)) if none_left is not None else "no money going out"),
    ], (1,)), "", "Worked out from " + basis + "."]
    if detail:
        lines += ["", detail]
    if biggest:
        lines += ["", biggest]
    if months_left is not None:
        gap = gap_for(cash, money_in, money_out, args.target)
        lines += ["", "**To make it last %d months:** %s" % (args.target, "it already does." if gap == 0 else "be %s a month better off, from more sales, lower costs, or both." % books.show(gap, symbol))]
    books.finish(*lines)


if __name__ == "__main__":
    main()
