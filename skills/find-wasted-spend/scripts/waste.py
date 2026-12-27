"""Find what leaves the account again and again, what went up, and what may have been paid twice."""
import argparse
from collections import Counter
from decimal import Decimal
from statistics import median

import books

RHYTHMS = (("weekly", 6, 8, 52, 4), ("monthly", 26, 35, 12, 3), ("quarterly", 85, 97, 4, 3), ("yearly", 355, 375, 1, 2))


def rhythm(dates):
    """How often a payee is paid, or None when there's no pattern."""
    gaps = [(b - a).days for a, b in zip(dates, dates[1:])]
    if not gaps:
        return None
    middle = median(gaps)
    for name, low, high, yearly, least in RHYTHMS:
        if low <= middle <= high and len(dates) >= least and sum(low - 3 <= gap <= high + 3 for gap in gaps) >= len(gaps) * 0.6:
            return name, yearly, high
    return None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bank", required=True, help="bank or card export (CSV), six months or more is best")
    parser.add_argument("--exclude", action="append", default=[], help="leave out rows containing this text, such as payroll")
    parser.add_argument("--dates", choices=("dmy", "mdy"))
    args = parser.parse_args()
    bank = books.read_bank(args.bank, args.dates, args.exclude)
    spending = [(when, text, -amount) for when, text, amount in bank.rows if amount < 0]
    if not spending:
        books.stop("There's no money going out in this file. If money out shows as plus, flip the signs first.")
    last_day = max(row[0] for row in bank.rows)
    payees = {}
    for when, text, amount in spending:
        payees.setdefault(books.tidy_name(text), []).append((when, amount))
    fixed, varies, rises, regular_dates = [], [], [], set()
    for name, paid in payees.items():
        found = rhythm([when for when, _ in paid])
        if not found:
            continue
        every, yearly, longest = found
        if (last_day - paid[-1][0]).days > longest + 10:
            continue
        amounts = [amount for _, amount in paid]
        latest = amounts[-1]
        level = len(set(amounts)) == 1 or len(set(amounts)) <= max(2, len(amounts) // 3)
        yearly_cost = (latest if level else sum(amounts) / len(amounts)) * yearly
        (fixed if level else varies).append((name, every, latest if level else sum(amounts) / len(amounts), yearly_cost, paid[-1][0]))
        usual_before = Counter(amounts[:-1]).most_common(1)[0][0] if len(amounts) > 1 else latest
        first = amounts[0]
        if level and latest > first * Decimal("1.02"):
            rises.append((name, first, latest, (latest - first) * yearly))
        if every == "weekly":
            regular_dates.add(name)
    twice = []
    for name, paid in payees.items():
        if name in regular_dates:
            continue
        for (day_a, a), (day_b, b) in zip(paid, paid[1:]):
            if a == b and (day_b - day_a).days <= 3:
                twice.append((name, a, day_a, day_b))
    symbol = bank.symbol
    fixed.sort(key=lambda row: -row[3])
    varies.sort(key=lambda row: -row[3])
    total = sum((row[3] for row in fixed), books.ZERO)
    lines = ["# Where money leaks out", "", "**%d regular payments at a set price, worth %s a year.**" % (len(fixed), books.show(total, symbol)), ""]
    if fixed:
        lines += [books.table(("Payee", "How often", "Now", "A year", "Last paid"), [(n, e, books.show(a, symbol, True), books.show(y, symbol), books.day(d)) for n, e, a, y, d in fixed], (2, 3)), ""]
    lines += ["## Went up in price", ""]
    lines += [books.table(("Payee", "Was", "Now", "Extra a year"), [(n, books.show(a, symbol, True), books.show(b, symbol, True), books.show(c, symbol)) for n, a, b, c in sorted(rises, key=lambda r: -r[3])], (1, 2, 3)) if rises else "Nothing found.", ""]
    lines += ["## Might have been paid twice", ""]
    lines += [books.table(("Payee", "Amount", "Paid on", "And again on"), [(n, books.show(a, symbol, True), books.day(x), books.day(y)) for n, a, x, y in twice], (1,)) if twice else "Nothing found.", ""]
    if varies:
        lines += ["## Regular, but the amount changes", "", books.table(("Payee", "How often", "Average", "About a year"), [(n, e, books.show(a, symbol), books.show(y, symbol)) for n, e, a, y, _ in varies], (2, 3)), ""]
    lines += ["Covers %s to %s. Payees are grouped by name, so check anything that looks merged or split." % (books.day(min(row[0] for row in bank.rows)), books.day(last_day))]
    books.finish(*lines)


if __name__ == "__main__":
    main()
