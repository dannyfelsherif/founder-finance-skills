"""The numbers block for an investor update, checked before it goes anywhere."""
import argparse
from decimal import Decimal

import books

MONTH = ("month", "date", "period")
SALES = ("revenue", "sales", "income", "mrr", "turnover")
COSTS = ("costs", "expenses", "spend", "money out")
CASH = ("cash", "bank", "cash at end", "closing cash", "bank balance")
CUSTOMERS = ("customers", "users", "paying customers", "clients")


def change(now, before):
    if before is None:
        return ""
    if before == 0:
        return "from 0"
    value = books.percent(now - before, abs(before))
    return value if value.startswith("-") else "+" + value


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--months", required=True, help="CSV: month, revenue, costs, cash at the end of the month, customers (optional)")
    parser.add_argument("--dates", choices=("dmy", "mdy"))
    args = parser.parse_args()
    rows = books.read_table(args.months, (MONTH, SALES, COSTS, CASH))
    texts = [books.pick(row, MONTH) for row in rows]
    if not all(texts):
        books.stop("Every row needs a month.")
    tidy = []
    for text in texts:
        tidy.append(text + "-01" if len(text) == 7 and text[4] == "-" else "1 " + text if text[:1].isalpha() and "," not in text and len(text.split()) == 2 else text)
    months = [books.month_start(day) for day in books.read_dates(tidy, args.dates)]
    if len(set(months)) != len(months):
        books.stop("The same month is in there twice.")
    symbol = books.symbol_in(*(value for row in rows for value in row.values()))
    data = []
    for month, row in sorted(zip(months, rows), key=lambda item: item[0]):
        blank = [name for name, group in (("revenue", SALES), ("costs", COSTS), ("cash", CASH)) if not books.pick(row, group)]
        if blank:
            books.stop("%s has no %s. Fill it in, or write 0 if it really was nothing." % (month.strftime("%b %Y"), " or ".join(blank)))
        data.append((month, books.money(books.pick(row, SALES)), abs(books.money(books.pick(row, COSTS))), books.money(books.pick(row, CASH)), books.money(books.pick(row, CUSTOMERS)) if books.pick(row, CUSTOMERS) else None))
    now, before = data[-1], data[-2] if len(data) > 1 else None
    if before and books.add_months(before[0], 1) != now[0]:
        books.stop("There's a gap before %s. Add the missing month so the changes are right." % now[0].strftime("%b %Y"))
    recent = data[-3:]
    burn = sum(row[2] - row[1] for row in recent) / len(recent)
    rows_out = [
        ("Revenue", books.show(now[1], symbol), change(now[1], before[1]) if before else ""),
        ("Costs", books.show(now[2], symbol), change(now[2], before[2]) if before else ""),
        ("Cash in the bank", books.show(now[3], symbol), change(now[3], before[3]) if before else ""),
    ]
    if now[4] is not None:
        rows_out.append(("Customers", format(int(now[4]), ","), "%+d" % int(now[4] - before[4]) if before and before[4] is not None else ""))
    rows_out.append(("Net burn (%d-month average)" % len(recent), books.show(burn, symbol) if burn > 0 else "none, cash positive", ""))
    rows_out.append(("Runway", "%s months" % books.one_place(max(now[3], books.ZERO) / burn) if burn > 0 else "not burning", ""))
    checks = []
    if before:
        moved, expected = now[3] - before[3], now[1] - now[2]
        gap = moved - expected
        if abs(gap) > max(Decimal(500), now[2] * Decimal("0.1")):
            checks.append("Cash moved by %s, but revenue minus costs says %s. Explain the %s gap before you send this: late customers, tax, a loan and new investment are the usual reasons." % (books.show(moved, symbol), books.show(expected, symbol), books.show(abs(gap), symbol)))
        if now[1] < before[1]:
            checks.append("Revenue fell. Say so near the top and say why. Investors will spot it.")
    if burn > 0 and now[3] / burn < 6:
        checks.append("Runway is under 6 months. Say what you're doing about it.")
    history = books.table(("Month", "Revenue", "Costs", "Cash"), [(m.strftime("%b %Y"), books.show(r, symbol), books.show(c, symbol), books.show(k, symbol)) for m, r, c, k, _ in data[-6:]], (1, 2, 3))
    books.finish("# Numbers for %s" % now[0].strftime("%B %Y"), "", books.table(("", "This month", "Change"), rows_out, (1, 2)), "", "## Last few months", "", history, "", "## Check before sending", "", "\n".join("- " + item for item in checks) if checks else "Nothing stands out.")


if __name__ == "__main__":
    main()
