"""Can I afford to hire? Plays the next months out with and without the new person."""
import argparse
from decimal import Decimal, ROUND_CEILING

import books


def play(cash, money_in, money_out, months, start=None, cost=books.ZERO, one_off=books.ZERO, extra=books.ZERO, ramp=0):
    """Cash at the end of each month. start is the month number (1 = next month) they join."""
    result = []
    for month in range(1, months + 1):
        cash += money_in - money_out
        if start and month >= start:
            cash -= cost + (one_off if month == start else books.ZERO)
            if month >= start + ramp:
                cash += extra
        result.append(cash)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cash", required=True)
    parser.add_argument("--money-in", required=True, help="usual money in per month")
    parser.add_argument("--money-out", required=True, help="usual money out per month")
    parser.add_argument("--salary", required=True, help="yearly pay before tax")
    parser.add_argument("--on-costs", default="20", help="employer taxes, pension and benefits as a %% of pay (default 20, an estimate)")
    parser.add_argument("--one-off", default="0", help="laptop, recruiter fee and so on")
    parser.add_argument("--extra-sales", default="0", help="extra sales a month you expect once they're up to speed")
    parser.add_argument("--margin", default="100", help="%% of those sales left after direct costs (default 100)")
    parser.add_argument("--ramp", type=int, default=3, help="months before the extra sales start (default 3)")
    parser.add_argument("--start", type=int, default=1, help="which month they join: 1 is next month")
    parser.add_argument("--months", type=int, default=12, help="how far to look (default 12)")
    parser.add_argument("--keep", type=int, default=3, help="months of costs to always keep in the bank (default 3)")
    args = parser.parse_args()
    if args.start < 1 or args.start > args.months or args.ramp < 0 or args.keep < 0:
        books.stop("--start must fall inside --months, and --ramp and --keep can't be negative.")
    cash, money_in, money_out, salary, one_off, sales = (books.money(v) for v in (args.cash, args.money_in, args.money_out, args.salary, args.one_off, args.extra_sales))
    on_costs, margin = books.money(args.on_costs.strip("%"), "a percentage"), books.money(args.margin.strip("%"), "a percentage")
    if not 0 < margin <= 100 or on_costs < 0 or salary <= 0:
        books.stop("Pay must be above zero, --on-costs can't be negative and --margin must be between 1 and 100.")
    symbol = books.symbol_in(args.cash, args.salary, args.money_in, args.money_out)
    cost = salary * (1 + on_costs / 100) / 12
    extra = sales * margin / 100
    before = play(cash, money_in, money_out, args.months)
    after = play(cash, money_in, money_out, args.months, args.start, cost, one_off, extra, args.ramp)
    cushion = (money_out + cost) * args.keep
    lowest = min(after)
    broke = next((number for number, value in enumerate(after, 1) if value < 0), None)
    broke_before = next((number for number, value in enumerate(before, 1) if value < 0), None)
    steady = money_in - money_out - cost + (extra if args.months >= args.start + args.ramp else books.ZERO)
    later = args.months + int(after[-1] / -steady) + 1 if not broke and steady < 0 else None
    if broke:
        answer = "**Not yet.** The cash would run out in month %d%s." % (broke, "" if not broke_before else ", and without the hire it runs out in month %d anyway" % broke_before)
    elif lowest < cushion:
        answer = "**It's tight.** You wouldn't run out in %d months, but you'd dip below %d months of costs.%s" % (args.months, args.keep, " You're already below that without them." if min(before) < money_out * args.keep else "")
    else:
        answer = "**Yes.** You'd keep at least %d months of costs in the bank the whole way." % args.keep
    if later:
        answer += " Cash is still falling at the end, and would run out around month %d." % later
    rows = [
        ("Real cost a month", books.show(cost, symbol)),
        ("Real cost a year", books.show(cost * 12, symbol)),
        ("Lowest cash without them", "%s (month %d)" % (books.show(min(before), symbol), before.index(min(before)) + 1)),
        ("Lowest cash with them", "%s (month %d)" % (books.show(lowest, symbol), after.index(lowest) + 1)),
        ("Cushion you wanted", books.show(cushion, symbol)),
        ("Extra sales a month to pay for themselves", books.show((cost / (margin / 100)).to_integral_value(rounding=ROUND_CEILING), symbol)),
    ]
    lines = ["# Can I afford this hire?", "", answer, "", books.table(("", "Amount"), rows, (1,))]
    if lowest < cushion:
        lines += ["", "**To make it a yes:** have %s more in the bank before they start, or cover it with sales." % books.show((cushion - lowest).to_integral_value(rounding=ROUND_CEILING), symbol)]
    lines += ["", books.table(("Month", "Without them", "With them"), [(n, books.show(a, symbol), books.show(b, symbol)) for n, (a, b) in enumerate(zip(before, after), 1)], (1, 2)), "",
              "Assumes %s%% on top of pay, joining in month %d, %s of extra sales a month from month %d, and everything else staying the same." % (on_costs.normalize().to_eng_string(), args.start, books.show(sales, symbol), args.start + args.ramp)]
    books.finish(*lines)


if __name__ == "__main__":
    main()
