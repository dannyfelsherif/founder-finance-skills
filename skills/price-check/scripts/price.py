"""Am I charging enough? Margin, break-even, and how many customers a price rise could cost you."""
import argparse
from decimal import Decimal, ROUND_CEILING, ROUND_FLOOR

import books


def can_lose(customers, margin, rise):
    """Most customers you could lose after a rise and still make at least as much."""
    return int((customers * rise / (margin + rise)).to_integral_value(rounding=ROUND_FLOOR)) if margin + rise > 0 else 0


def must_gain(customers, margin, cut):
    """Extra customers needed after a discount to make the same. None when every sale loses money."""
    return int((customers * cut / (margin - cut)).to_integral_value(rounding=ROUND_CEILING)) if margin > cut else None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--price", required=True, help="what one customer pays (per month, job or item)")
    parser.add_argument("--cost", required=True, help="what it costs you to serve that one customer")
    parser.add_argument("--customers", type=int, required=True, help="how many you serve in the same period")
    parser.add_argument("--overheads", default="0", help="costs you pay however many customers you have, same period")
    parser.add_argument("--changes", default="5,10,20,-10,-20", help="price changes to test, in %%")
    args = parser.parse_args()
    price, cost, overheads = books.money(args.price), books.money(args.cost), books.money(args.overheads)
    if price <= 0 or cost < 0 or overheads < 0 or args.customers < 1:
        books.stop("Price and customers must be above zero, and costs can't be negative.")
    symbol = books.symbol_in(args.price, args.cost, args.overheads)
    margin = price - cost
    customers = Decimal(args.customers)
    profit = margin * customers - overheads
    if margin <= 0:
        answer = "**No. You lose %s on every sale.** More customers makes it worse. Fix the price or the cost first." % books.show(-margin, symbol, True) if margin < 0 else "**No. You make nothing on each sale**, so there's nothing left for your other costs."
    elif profit < 0:
        answer = "**Not at this size.** Each sale makes money, but you're %s short of covering your other costs." % books.show(-profit, symbol)
    else:
        answer = "**You're covering your costs**, with %s left over." % books.show(profit, symbol)
    even = "never at this price" if margin <= 0 else format(int((overheads / margin).to_integral_value(rounding=ROUND_CEILING)), ",")
    rows = []
    for text in args.changes.split(","):
        change = books.money(text.strip().strip("%"), "a percentage")
        if change <= -100:
            books.stop("A price cut has to be less than 100%.")
        if change == 0:
            continue
        moved = price * abs(change) / 100
        new_price = price + (moved if change > 0 else -moved)
        same = (new_price - cost) * customers - overheads
        if change > 0:
            effect = "can lose %s and still make as much" % format(can_lose(customers, margin, moved), ",") if margin >= 0 else "check the new price covers the cost"
        else:
            need = must_gain(customers, margin, moved)
            effect = "every sale loses money" if need is None else "need %s more to make the same" % format(need, ",")
        rows.append(("%+d%%" % change if change == change.to_integral_value() else "%+.1f%%" % change, books.show(new_price, symbol, True), books.show(same, symbol), effect))
    books.finish(
        "# Am I charging enough?", "", answer, "",
        books.table(("", "Amount"), [
            ("Price", books.show(price, symbol, True)),
            ("Left after the cost of serving them", "%s (%s)" % (books.show(margin, symbol, True), books.percent(margin, price))),
            ("Customers needed to break even", even),
            ("Customers now", format(args.customers, ",")),
            ("Left after everything", books.show(profit, symbol)),
        ], (1,)), "", "## If you changed the price", "",
        books.table(("Change", "New price", "Left over if nobody leaves", "Customers"), rows, (1, 2)), "",
        "This is the maths, not a prediction. It can't know how your customers will react.")


if __name__ == "__main__":
    main()
