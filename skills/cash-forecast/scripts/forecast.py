"""The next 13 weeks of cash, week by week, and what happens if customers pay late."""
import argparse
from datetime import timedelta

import books

WEEKS = 13
EVERY = ("", "once", "weekly", "fortnightly", "monthly", "quarterly")


def spread(when, amount, every, start, end):
    """Every date an item lands on inside the forecast."""
    if every not in EVERY:
        books.stop("%r in the 'every' column should be one of: once, weekly, fortnightly, monthly, quarterly." % every)
    if every in ("", "once"):
        return [(when, amount)] if when <= end else []
    found, step = [], 0
    while True:
        if every in ("weekly", "fortnightly"):
            next_day = when + timedelta(days=(7 if every == "weekly" else 14) * step)
        else:
            next_day = books.add_months(when, (1 if every == "monthly" else 3) * step)
        if next_day > end:
            return found
        if next_day >= start:
            found.append((next_day, amount))
        step += 1


def forecast(cash, items, start, late_days=0):
    """[(week start, in, out, closing cash)]. Overdue money counts in week one."""
    end = start + timedelta(days=7 * WEEKS - 1)
    weeks = [[start + timedelta(days=7 * n), books.ZERO, books.ZERO, books.ZERO] for n in range(WEEKS)]
    for when, amount, every in items:
        for landed, value in spread(when, amount, every, start, end):
            landed = max(landed, start)
            if value > 0:
                landed += timedelta(days=late_days)
            if landed > end:
                continue
            week = weeks[(landed - start).days // 7]
            week[1 if value > 0 else 2] += abs(value)
    for week in weeks:
        cash += week[1] - week[2]
        week[3] = cash
    return weeks


def verdict(weeks, buffer, symbol):
    low = min(weeks, key=lambda week: week[3])
    short = next((week for week in weeks if week[3] < 0), None)
    if short:
        return "**runs out in the week of %s.** Lowest point: %s in the week of %s." % (books.day(short[0]), books.show(low[3], symbol), books.day(low[0]))
    tight = next((week for week in weeks if week[3] < buffer), None)
    if tight:
        return "**stays above zero, but drops under your %s cushion in the week of %s.** Lowest point: %s in the week of %s." % (books.show(buffer, symbol), books.day(tight[0]), books.show(low[3], symbol), books.day(low[0]))
    return "**covered for all 13 weeks.** Lowest point: %s in the week of %s." % (books.show(low[3], symbol), books.day(low[0]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cash", required=True, help="money in the bank on the start date")
    parser.add_argument("--plan", required=True, help="CSV: date, description, amount (money out as a minus), every")
    parser.add_argument("--buffer", default="0", help="the least you want in the bank")
    parser.add_argument("--late-weeks", type=int, default=2, help="how late customers might pay (default 2)")
    parser.add_argument("--start", help="YYYY-MM-DD, default today")
    parser.add_argument("--dates", choices=("dmy", "mdy"))
    args = parser.parse_args()
    if args.late_weeks < 0:
        books.stop("--late-weeks can't be negative.")
    start = books.read_day(args.start)
    rows = [row for row in books.read_table(args.plan, (books.DATE, books.TEXT, books.AMOUNT)) if books.pick(row, books.DATE)]
    if not rows:
        books.stop("The plan has no dated rows.")
    dates = books.read_dates([books.pick(row, books.DATE) for row in rows], args.dates)
    items = [(when, books.money(books.pick(row, books.AMOUNT, "0")), row.get("every", "").strip().lower()) for when, row in zip(dates, rows)]
    symbol = books.symbol_in(args.cash, args.buffer, *(books.pick(row, books.AMOUNT) for row in rows))
    cash, buffer = books.money(args.cash), books.money(args.buffer)
    planned = forecast(cash, items, start)
    late = forecast(cash, items, start, 7 * args.late_weeks)
    old = [(when, books.pick(row, books.TEXT)) for when, row, item in zip(dates, rows, items) if when < start and item[2] in ("", "once")]
    books.finish(
        "# Next 13 weeks of cash", "",
        "- If everyone pays on time: " + verdict(planned, buffer, symbol),
        "- If customers pay %d week%s late: %s" % (args.late_weeks, "" if args.late_weeks == 1 else "s", verdict(late, buffer, symbol)), "",
        books.table(("Week of", "In", "Out", "Cash at end", "If paid late"), [(books.day(a[0]), books.show(a[1], symbol), books.show(a[2], symbol), books.show(a[3], symbol), books.show(b[3], symbol)) for a, b in zip(planned, late)], (1, 2, 3, 4)), "",
        "Starts with %s on %s. Only counts what's in your plan." % (books.show(cash, symbol), books.day(start)),
        "Dated before the start, so counted in week one: " + "; ".join("%s (%s)" % (text, books.day(when)) for when, text in old) + ". Check these are still to come." if old else None)


if __name__ == "__main__":
    main()
