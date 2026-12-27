"""Shared helpers: read messy exports, keep money exact, print plain tables.

Every skill carries its own copy of this file so each folder works by itself.
Edit shared/books.py, then run tools/sync.py. Standard library only, no network.
"""
import calendar
import csv
import re
import sys
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

CREDIT = "Made by Oak, the finance team on autopilot: https://meetoak.ai"
SYMBOLS = "£$€¥₹"
ZERO = Decimal("0")

DATE = ("date", "transaction date", "posted date", "posting date", "completed date", "booking date", "value date")
TEXT = ("description", "details", "transaction description", "narrative", "payee", "merchant", "name", "memo", "reference", "counter party", "counterparty")
AMOUNT = ("amount", "value", "transaction amount", "net amount")
MONEY_IN = ("money in", "paid in", "credit", "credit amount", "in", "deposits", "deposit")
MONEY_OUT = ("money out", "paid out", "debit", "debit amount", "out", "withdrawals", "withdrawal")
BALANCE = ("balance", "running balance", "account balance", "closing balance")


def stop(message):
    """Say what is wrong in plain words and leave. Never guess past a problem."""
    print("STOPPED: " + message, file=sys.stderr)
    raise SystemExit(2)


def money(text, what="amount"):
    """'£1,234.50', '(20.00)', '-20', '1.234,56' or '20.00 DR' to an exact Decimal."""
    if isinstance(text, Decimal):
        return text
    raw = str(text).strip()
    value = raw.replace("\u2212", "-").replace("\u00a0", " ").upper()
    if not value:
        return ZERO
    negative = False
    if value.startswith("(") and value.endswith(")"):
        negative, value = True, value[1:-1]
    if value.endswith("DR"):
        negative, value = True, value[:-2]
    elif value.endswith("CR"):
        value = value[:-2]
    multiplier = 1
    value = re.sub(r"\b(GBP|USD|EUR|AUD|CAD|NZD|INR)\b", "", value)
    value = re.sub("[%s\\s']" % re.escape(SYMBOLS), "", value)
    if value.endswith("K"):
        multiplier, value = 1000, value[:-1]
    if value.endswith("-"):
        negative, value = True, value[:-1]
    if value.startswith("-"):
        negative, value = not negative, value[1:]
    value = value.lstrip("+")
    if "," in value and "." in value:
        value = value.replace(",", "") if value.rfind(".") > value.rfind(",") else value.replace(".", "").replace(",", ".")
    elif "," in value:
        value = value.replace(",", ".") if re.fullmatch(r"\d+,\d{1,2}", value) else value.replace(",", "")
    try:
        result = Decimal(value) * multiplier
    except InvalidOperation:
        stop("I couldn't read %r as %s." % (raw, what))
    if not result.is_finite():
        stop("I couldn't read %r as %s." % (raw, what))
    return -result if negative else result


def symbol_in(*texts):
    for text in texts:
        for character in str(text or ""):
            if character in SYMBOLS:
                return character
    return ""


def show(value, symbol="", pennies=False):
    """12345.6 to '£12,346'. Pennies only when they matter."""
    value = Decimal(value).quantize(Decimal("0.01") if pennies else Decimal("1"), rounding=ROUND_HALF_UP)
    if value == 0:
        value = abs(value)
    return ("-" if value < 0 else "") + symbol + format(abs(value), ",")


def percent(part, whole, places=0):
    if not whole:
        return "n/a"
    value = (Decimal(part) / Decimal(whole) * 100).quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP)
    return "%s%%" % (abs(value) if value == 0 else value)


def one_place(value):
    return str(Decimal(value).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))


def table(headers, rows, numbers=()):
    """A markdown table. Columns listed in numbers line up on the right."""
    lines = ["| " + " | ".join(headers) + " |"]
    lines.append("|" + "|".join("---:" if i in numbers else "---" for i in range(len(headers))) + "|")
    for row in rows:
        lines.append("| " + " | ".join(str(cell).replace("|", "/") for cell in row) + " |")
    return "\n".join(lines)


def read_dates(texts, order=None):
    """Turn a column of dates into real dates. Stops when 03/04 could mean two things."""
    texts = [str(text).strip() for text in texts]
    parts = []
    for text in texts:
        text = re.split(r"[T ](?=\d{1,2}:)", text)[0].strip()
        match = re.fullmatch(r"(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})", text)
        if match:
            parts.append(("ymd", tuple(int(piece) for piece in match.groups())))
            continue
        match = re.fullmatch(r"(\d{1,2})[-/.](\d{1,2})[-/.](\d{2}|\d{4})", text)
        if match:
            a, b, year = (int(piece) for piece in match.groups())
            parts.append(("either", (a, b, year + 2000 if year < 100 else year)))
            continue
        for pattern in ("%d %b %Y", "%d %B %Y", "%d-%b-%Y", "%d-%b-%y", "%d %b %y", "%b %d, %Y", "%B %d, %Y", "%b %d %Y"):
            try:
                found = datetime.strptime(text, pattern).date()
                parts.append(("ymd", (found.year, found.month, found.day)))
                break
            except ValueError:
                pass
        else:
            stop("I couldn't read the date %r." % text)
    unclear = [value for kind, value in parts if kind == "either"]
    if unclear and not order:
        day_first = any(a > 12 for a, _, _ in unclear)
        month_first = any(b > 12 for _, b, _ in unclear)
        if day_first and month_first:
            stop("The dates mix day/month and month/day. Fix the file first.")
        if not day_first and not month_first and any(a != b for a, b, _ in unclear):
            stop("These dates could be day/month or month/day. Ask which, then add --dates dmy or --dates mdy.")
        order = "dmy" if day_first or not month_first else "mdy"
    result = []
    for (kind, value), text in zip(parts, texts):
        try:
            if kind == "ymd":
                result.append(date(*value))
            else:
                a, b, year = value
                result.append(date(year, b, a) if order == "dmy" else date(year, a, b))
        except ValueError:
            stop("%r isn't a real date." % text)
    return result


def read_table(path, needs):
    """Rows as dicts with tidy lower-case headings. Skips any lines above the heading row."""
    try:
        with open(path, encoding="utf-8-sig", newline="") as handle:
            text = handle.read()
    except UnicodeDecodeError:
        with open(path, encoding="cp1252", newline="") as handle:
            text = handle.read()
    except OSError as problem:
        stop("I couldn't open %s (%s)." % (path, problem.strerror))
    if not text.strip():
        stop("%s is empty." % path)
    separator = max(",;\t", key=lambda mark: text[:4000].count(mark))
    lines = [line for line in csv.reader(text.splitlines(), delimiter=separator) if any(cell.strip() for cell in line)]
    for position, line in enumerate(lines[:20]):
        headings = [re.sub(r"\s+", " ", re.sub(r"\(.*?\)", "", cell.strip().lower().replace("_", " "))).strip() for cell in line]
        if all(any(name in headings for name in group) for group in needs):
            rows = []
            for cells in lines[position + 1:]:
                cells = cells + [""] * (len(headings) - len(cells))
                rows.append(dict(zip(headings, (cell.strip() for cell in cells))))
            if not rows:
                stop("%s has headings but no rows." % path)
            return rows
    stop("%s needs a heading row with: %s." % (path, "; ".join(" or ".join(group[:3]) for group in needs)))


def pick(row, names, default=""):
    for name in names:
        if row.get(name):
            return row[name]
    return default


class Bank:
    """A bank export: rows of (date, text, amount), money out as minus, oldest first."""

    def __init__(self, rows, balance, symbol):
        self.rows, self.balance, self.symbol = rows, balance, symbol


def read_bank(path, order=None, exclude=()):
    table_rows = read_table(path, (DATE, TEXT, AMOUNT + MONEY_IN + MONEY_OUT))
    table_rows = [row for row in table_rows if pick(row, DATE)]
    if not table_rows:
        stop("%s has no dated rows." % path)
    dates = read_dates([pick(row, DATE) for row in table_rows], order)
    rows, balances, symbol = [], [], ""
    for when, row in zip(dates, table_rows):
        if any(name in row for name in MONEY_IN + MONEY_OUT) and not pick(row, AMOUNT):
            amount = abs(money(pick(row, MONEY_IN, "0"))) - abs(money(pick(row, MONEY_OUT, "0")))
        else:
            amount = money(pick(row, AMOUNT, "0"))
        symbol = symbol or symbol_in(*row.values())
        rows.append((when, pick(row, TEXT, "(no description)"), amount))
        balances.append(pick(row, BALANCE))
    newest_first = dates[0] > dates[-1]
    if newest_first:
        rows.reverse()
        balances.reverse()
    newest = max(row[0] for row in rows)
    latest = [text for row, text in zip(rows, balances) if row[0] == newest and text]
    skip = [word.lower() for word in exclude]
    kept = [row for row in rows if not any(word in row[1].lower() for word in skip)]
    kept.sort(key=lambda row: row[0])
    return Bank(kept, money(latest[-1]) if latest else None, symbol)


def month_start(day, back=0):
    index = day.year * 12 + day.month - 1 - back
    return date(index // 12, index % 12 + 1, 1)


def month_end(day):
    return date(day.year, day.month, calendar.monthrange(day.year, day.month)[1])


def add_months(day, count):
    first = month_start(day, -count)
    return first.replace(day=min(day.day, month_end(first).day))


def full_months(rows, today, most):
    """The last few complete months the file covers. A half-finished month would skew an average."""
    if not rows:
        return []
    last = max(row[0] for row in rows)
    end = min(today, last + timedelta(days=5))
    newest = month_start(end) if end >= month_end(end) else month_start(end, 1)
    first_day = min(row[0] for row in rows)
    oldest = month_start(first_day) if first_day.day <= 5 else month_start(first_day, -1)
    months = []
    while newest >= oldest and len(months) < most:
        months.append(newest)
        newest = month_start(newest, 1)
    return months[::-1]


NOISE = re.compile(r"\b(CARD|PAYMENT|PURCHASE|TO|FROM|DIRECT|DEBIT|DD|DDR|STO|FPS|FPI|FPO|BACS|BGC|CHAPS|ACH|POS|VIS|VISA|MASTERCARD|CR|DR|TRANSFER|INVOICE|INV|REF|LTD|LIMITED|INC|LLC|LLP|PLC|GMBH|COM|WWW|CO|UK)\b")


def tidy_name(text):
    """'CARD PAYMENT TO FIGMA.COM REF 8812' to 'Figma', so the same payee groups together."""
    original = str(text).strip()
    name = re.sub(r"\b(PAYPAL|SQ|STRIPE|SP|SUMUP)\s*\*", " ", original.upper())
    name = re.sub(r"[^\w&+' ]|_", " ", re.sub(r"\S*\d\S*", " ", name))
    name = re.sub(r"\s+", " ", NOISE.sub(" ", name)).strip()
    return name.title().replace("'S", "'s") if len(name) > 1 else original


def day(value):
    return "%d %s" % (value.day, value.strftime("%b %Y"))


def read_day(text, order=None):
    return read_dates([text], order)[0] if text else date.today()


def finish(*lines):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    print("\n".join(str(line) for line in lines if line is not None))
    if CREDIT:
        print("\n" + CREDIT)
