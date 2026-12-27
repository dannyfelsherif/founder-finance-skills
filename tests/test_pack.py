"""python3 -m unittest discover tests"""
import contextlib
import importlib.util
import io
import json
import pathlib
import re
import subprocess
import sys
import tempfile
import unittest
from datetime import date
from decimal import Decimal as D

ROOT = pathlib.Path(__file__).resolve().parent.parent
SKILLS = sorted(path.parent for path in (ROOT / "skills").glob("*/SKILL.md"))
EXAMPLES = ROOT / "examples"


def load(path):
    sys.path.insert(0, str(path.parent))
    try:
        spec = importlib.util.spec_from_file_location(path.stem + "_under_test", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module
    finally:
        sys.path.pop(0)


books = load(ROOT / "shared" / "books.py")


def run(skill, script, *args):
    return subprocess.run([sys.executable, str(ROOT / "skills" / skill / "scripts" / script), *map(str, args)], capture_output=True, text=True, encoding="utf-8")


def stops(call, *args):
    with contextlib.redirect_stderr(io.StringIO()) as said:
        try:
            call(*args)
        except SystemExit:
            return said.getvalue()
    return ""


class Files(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)

    def file(self, text, name="file.csv", encoding="utf-8"):
        path = pathlib.Path(self.folder.name) / name
        path.write_bytes(text.encode(encoding))
        return path


class Money(unittest.TestCase):
    def test_reads_the_ways_banks_write_money(self):
        for text, value in {"£1,234.50": "1234.50", "(20.00)": "-20.00", "-20": "-20", "20.00 DR": "-20.00", "20.00 CR": "20.00", "1.234,56": "1234.56", "12,5": "12.5", "1,234": "1234", "€ 1 234,56": "1234.56", "+7": "7", "20-": "-20", "\u221220": "-20", "35k": "35000", "USD 10": "10", "": "0"}.items():
            self.assertEqual(books.money(text), D(value), text)

    def test_stops_instead_of_guessing(self):
        for text in ("n/a", "12.3.4", "nan", "ten"):
            self.assertIn("STOPPED", stops(books.money, text), text)

    def test_shows_money(self):
        self.assertEqual(books.show(D("-1234.5"), "£"), "-£1,235")
        self.assertEqual(books.show(D("-0.2"), "£"), "£0")
        self.assertEqual(books.show(D("9.5"), "$", True), "$9.50")


class Dates(unittest.TestCase):
    def test_works_out_the_order_from_the_whole_column(self):
        self.assertEqual(books.read_dates(["03/04/2026", "25/04/2026"])[0], date(2026, 4, 3))
        self.assertEqual(books.read_dates(["03/04/2026", "04/25/2026"])[0], date(2026, 3, 4))
        self.assertEqual(books.read_dates(["2026-04-03", "3 Apr 2026", "Apr 3, 2026", "2026-04-03T09:30:00Z"]), [date(2026, 4, 3)] * 4)

    def test_asks_when_the_order_is_unclear(self):
        self.assertIn("--dates", stops(books.read_dates, ["03/04/2026", "05/06/2026"]))
        self.assertEqual(books.read_dates(["03/04/2026"], "mdy"), [date(2026, 3, 4)])

    def test_refuses_dates_that_do_not_exist(self):
        self.assertIn("real date", stops(books.read_dates, ["2026-02-30"]))

    def test_month_ends(self):
        self.assertEqual(books.add_months(date(2027, 1, 31), 1), date(2027, 2, 28))
        self.assertEqual(books.add_months(date(2026, 12, 15), 2), date(2027, 2, 15))


class BankFiles(Files):
    def test_newest_first_with_lines_above_the_headings(self):
        bank = books.read_bank(self.file("Account,12345678\n\nDate,Details,Paid out,Paid in,Balance\n31/12/2026,Rent,£50.00,,£150.00\n30/12/2026,Sale,,£100.00,£200.00\n"))
        self.assertEqual([row[2] for row in bank.rows], [D("100"), D("-50")])
        self.assertEqual((bank.balance, bank.symbol), (D("150.00"), "£"))

    def test_semicolons_commas_and_old_encoding(self):
        bank = books.read_bank(self.file("Booking date;Description;Amount\n2026-01-02;Café;-1.234,56\n", encoding="cp1252"))
        self.assertEqual(bank.rows, [(date(2026, 1, 2), "Café", D("-1234.56"))])

    def test_says_which_heading_is_missing(self):
        self.assertIn("heading row", stops(books.read_bank, self.file("Date,Amount\n2026-01-01,5\n")))

    def test_half_finished_months_are_left_out(self):
        rows = [(date(2026, month, 2), "x", D(1)) for month in range(1, 13)]
        self.assertEqual(books.full_months(rows + [(date(2026, 12, 14), "x", D(1))], date(2026, 12, 15), 3), [date(2026, 9, 1), date(2026, 10, 1), date(2026, 11, 1)])
        self.assertEqual(books.full_months(rows + [(date(2026, 12, 30), "x", D(1))], date(2027, 1, 4), 1), [date(2026, 12, 1)])
        self.assertEqual(books.full_months([(date(2026, 5, 20), "x", D(1)), (date(2026, 6, 30), "x", D(1))], date(2026, 7, 2), 6), [date(2026, 6, 1)])

    def test_the_same_payee_groups_together(self):
        self.assertEqual({books.tidy_name(text) for text in ("CARD PAYMENT TO INKWELL REF 8812", "Inkwell 0412", "PAYPAL *INKWELL", "inkwell.com")}, {"Inkwell"})
        self.assertEqual(books.tidy_name("12345"), "12345")


class Runway(unittest.TestCase):
    script = load(ROOT / "skills/cash-runway/scripts/runway.py")

    def test_the_sum(self):
        months, ends = self.script.runway(D(42000), D(15000), D(21000), date(2026, 12, 31))
        self.assertEqual((months, ends), (D(7), date(2027, 8, 1)))

    def test_not_burning_and_already_empty(self):
        self.assertEqual(self.script.runway(D(100), D(20), D(20), date(2026, 1, 1)), (None, None))
        self.assertEqual(self.script.runway(D(-5), D(0), D(20), date(2026, 1, 1)), (D(0), date(2026, 1, 1)))

    def test_the_gap_really_gets_you_there(self):
        gap = self.script.gap_for(D(42000), D(15000), D(21000), 12)
        self.assertEqual(gap, D(2500))
        self.assertGreaterEqual(self.script.runway(D(42000), D(15000) + gap, D(21000), date(2026, 1, 1))[0], 12)

    def test_points_out_a_one_off(self):
        result = run("cash-runway", "runway.py", "--bank", EXAMPLES / "bank.csv", "--today", "2026-12-31")
        self.assertIn("**8.6 months left**", result.stdout)
        self.assertIn("FELLSIDE LAPTOPS", result.stdout)
        self.assertIn("10.8 months", run("cash-runway", "runway.py", "--bank", EXAMPLES / "bank.csv", "--today", "2026-12-31", "--exclude", "fellside").stdout)

    def test_asks_for_cash_when_the_file_has_no_balance(self):
        with tempfile.TemporaryDirectory() as folder:
            path = pathlib.Path(folder, "b.csv")
            path.write_text("Date,Description,Amount\n" + "".join("2026-%02d-02,x,-10\n" % month for month in range(1, 7)), encoding="utf-8")
            result = run("cash-runway", "runway.py", "--bank", path, "--today", "2026-06-30")
        self.assertEqual(result.returncode, 2)
        self.assertIn("--cash", result.stderr)


class Forecast(unittest.TestCase):
    script = load(ROOT / "skills/cash-forecast/scripts/forecast.py")
    start = date(2027, 1, 1)

    def test_every_pound_is_counted_once(self):
        items = [(date(2027, 1, 7), D(100), "once"), (date(2027, 1, 28), D(-40), "monthly"), (date(2027, 1, 4), D(-1), "weekly")]
        weeks = self.script.forecast(D(500), items, self.start)
        self.assertEqual(len(weeks), 13)
        self.assertEqual(weeks[-1][3], D(500) + 100 - 40 * 3 - 13)

    def test_month_end_payments_stay_at_month_end(self):
        self.assertEqual([when for when, _ in self.script.spread(date(2027, 1, 31), D(-1), "monthly", self.start, date(2027, 4, 1))], [date(2027, 1, 31), date(2027, 2, 28), date(2027, 3, 31)])

    def test_late_moves_money_in_and_never_money_out(self):
        weeks = self.script.forecast(D(0), [(date(2027, 1, 1), D(10), ""), (date(2027, 1, 1), D(-3), "")], self.start, 14)
        self.assertEqual([week[3] for week in weeks[:3]], [D(-3), D(-3), D(7)])

    def test_overdue_money_lands_in_week_one(self):
        self.assertEqual(self.script.forecast(D(0), [(date(2026, 12, 1), D(10), "once")], self.start)[0][3], D(10))

    def test_an_old_monthly_item_only_counts_from_the_start(self):
        self.assertEqual(self.script.forecast(D(0), [(date(2026, 6, 15), D(-1), "monthly")], self.start)[-1][3], D(-3))

    def test_the_sample(self):
        result = run("cash-forecast", "forecast.py", "--cash", 26355, "--plan", EXAMPLES / "plan.csv", "--start", "2027-01-01", "--buffer", 10000, "--late-weeks", 3)
        self.assertIn("12,405", result.stdout)
        self.assertIn("drops under your 10,000 cushion", result.stdout)


class Hire(unittest.TestCase):
    script = load(ROOT / "skills/can-i-hire/scripts/hire.py")

    def test_month_by_month(self):
        self.assertEqual(self.script.play(D(1000), D(100), D(50), 4, 2, D(80), D(200), D(60), 1), [D(1050), D(820), D(850), D(880)])

    def test_the_three_answers(self):
        base = ("--money-in", 10000, "--money-out", 9000, "--salary", 24000, "--on-costs", 0)
        self.assertIn("**Yes.**", run("can-i-hire", "hire.py", "--cash", 90000, *base).stdout)
        tight = run("can-i-hire", "hire.py", "--cash", 30000, *base).stdout
        self.assertIn("**It's tight.**", tight)
        self.assertIn("around month 31", tight)
        self.assertIn("**Not yet.** The cash would run out in month 6", run("can-i-hire", "hire.py", "--cash", 5000, *base).stdout)


class Price(unittest.TestCase):
    script = load(ROOT / "skills/price-check/scripts/price.py")

    def test_losing_exactly_that_many_still_pays_and_one_more_does_not(self):
        for customers in (7, 40, 140, 999):
            for margin in (D(3), D(57), D("12.35")):
                for rise in (D(1), D("7.9"), D(20)):
                    lost = self.script.can_lose(D(customers), margin, rise)
                    self.assertGreaterEqual((customers - lost) * (margin + rise), customers * margin)
                    self.assertLess((customers - lost - 1) * (margin + rise), customers * margin)

    def test_gaining_exactly_that_many_is_the_fewest_that_works(self):
        for customers in (7, 40, 140, 999):
            for margin, cut in ((D(57), D("7.9")), (D(12), D(5)), (D("3.3"), D("0.4"))):
                need = self.script.must_gain(D(customers), margin, cut)
                self.assertGreaterEqual((customers + need) * (margin - cut), customers * margin)
                self.assertLess((customers + need - 1) * (margin - cut), customers * margin)
        self.assertIsNone(self.script.must_gain(D(10), D(5), D(5)))

    def test_losing_money_on_each_sale(self):
        self.assertIn("You lose $5.00 on every sale", run("price-check", "price.py", "--price", "$10", "--cost", 15, "--customers", 3).stdout)


class Invoices(Files):
    def test_the_sample_adds_up(self):
        out = run("chase-invoices", "owed.py", "--invoices", EXAMPLES / "invoices.csv", "--today", "2026-12-31").stdout
        self.assertIn("**18,000 owed, 9,100 of it late.**", out)
        self.assertLess(out.index("Lantern Books"), out.index("Copper Kettle"))
        self.assertNotIn("8,200.00", out)

    def test_due_today_is_not_late_and_paid_or_void_is_ignored(self):
        path = self.file("Customer,Invoice,Due date,Amount,Status\nA,1,2026-05-01,£10,Sent\nB,2,2026-01-01,£99,Void\nC,3,2026-01-01,£99,Paid\n")
        self.assertIn("**£10 owed, £0 of it late.**", run("chase-invoices", "owed.py", "--invoices", path, "--today", "2026-05-01").stdout)

    def test_needs_terms_when_there_is_no_due_date(self):
        path = self.file("Customer,Invoice,Invoice date,Amount\nA,1,2026-05-01,10\n")
        self.assertEqual(run("chase-invoices", "owed.py", "--invoices", path).returncode, 2)
        self.assertIn("1 days", run("chase-invoices", "owed.py", "--invoices", path, "--terms", 30, "--today", "2026-06-01").stdout)

    def test_everything_paid(self):
        path = self.file("Customer,Invoice,Due date,Amount,Paid\nA,1,2026-05-01,10,10\n")
        self.assertIn("**Nobody.**", run("chase-invoices", "owed.py", "--invoices", path).stdout)


class Waste(Files):
    def test_the_sample(self):
        out = run("find-wasted-spend", "waste.py", "--bank", EXAMPLES / "bank.csv", "--exclude", "payroll").stdout
        for text in ("| Inkwell Design Suite | 212.00 | 268.00 | 672 |", "| Pixel And Pine Stock Photos | 349.00 | 20 Oct 2026 | 22 Oct 2026 |", "7 regular payments"):
            self.assertIn(text, out)

    def test_cancelled_ones_are_left_out(self):
        rows = "".join("2026-%02d-05,Oldtool,-10\n" % month for month in range(1, 6)) + "".join("2026-%02d-06,Newtool,-20\n" % month for month in range(1, 13))
        out = run("find-wasted-spend", "waste.py", "--bank", self.file("Date,Description,Amount\n" + rows)).stdout
        self.assertIn("Newtool", out)
        self.assertNotIn("Oldtool", out)

    def test_flipped_signs(self):
        result = run("find-wasted-spend", "waste.py", "--bank", self.file("Date,Description,Amount\n2026-01-01,Tool,10\n"))
        self.assertIn("flip the signs", result.stderr)


class Risk(Files):
    def test_the_sample_matches_the_runway_skill(self):
        out = run("customer-risk", "risk.py", "--bank", EXAMPLES / "bank.csv", "--today", "2026-12-31").stdout
        for text in ("**Harbour Foods Group is 58% of your income.**", "8.6 months", "2.3 months"):
            self.assertIn(text, out)

    def test_works_from_a_sales_list(self):
        path = self.file("Customer,Date,Amount\nA,2026-01-02,$75\nB,2026-01-31,$25\n")
        out = run("customer-risk", "risk.py", "--sales", path, "--cash", 100, "--money-out", 125, "--today", "2026-01-31").stdout
        self.assertIn("**A is 75% of your income.**", out)
        self.assertIn("4.0 months", out)
        self.assertIn("1.0 months", out)


class Update(Files):
    def test_the_sample(self):
        out = run("investor-update", "update.py", "--months", EXAMPLES / "months.csv").stdout
        self.assertIn("8.6 months", out)
        self.assertIn("Revenue fell", out)

    def test_spots_cash_that_does_not_add_up(self):
        out = run("investor-update", "update.py", "--months", self.file("month,revenue,costs,cash\nNov 2026,1000,2000,50000\nDec 2026,1000,2000,30000\n")).stdout
        self.assertIn("Explain the 19,000 gap", out)

    def test_stops_on_blanks_and_missing_months(self):
        self.assertIn("no cash", run("investor-update", "update.py", "--months", self.file("month,revenue,costs,cash\n2026-12,1,2,\n")).stderr)
        self.assertIn("gap before", run("investor-update", "update.py", "--months", self.file("month,revenue,costs,cash\n2026-10,1,2,3\n2026-12,1,2,3\n")).stderr)


class Pack(unittest.TestCase):
    def test_every_skill_follows_the_format(self):
        self.assertEqual(len(SKILLS), 8)
        for folder in SKILLS:
            text = (folder / "SKILL.md").read_text(encoding="utf-8")
            name = re.search(r"^name: (.+)$", text, re.M).group(1)
            description = re.search(r"^description: (.+)$", text, re.M).group(1)
            self.assertEqual(name, folder.name)
            self.assertRegex(name, r"^[a-z0-9]+(-[a-z0-9]+)*$")
            self.assertLessEqual(len(description), 1024)
            self.assertNotIn(": ", description)
            for script in re.findall(r"scripts/\w+\.py", text):
                self.assertTrue((folder / script).exists(), script)

    def test_every_skill_works_alone(self):
        shared = (ROOT / "shared" / "books.py").read_bytes()
        for folder in SKILLS:
            self.assertEqual((folder / "scripts" / "books.py").read_bytes(), shared, "run tools/sync.py")

    def test_nothing_goes_online(self):
        for path in (ROOT / "skills").glob("*/scripts/*.py"):
            self.assertNotRegex(path.read_text(encoding="utf-8"), r"import (socket|urllib|http|requests|subprocess)|from (urllib|http)")

    def test_the_readme_lists_every_skill(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        for folder in SKILLS:
            self.assertIn("skills/%s" % folder.name, readme)

    def test_versions_match(self):
        version = json.loads((ROOT / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))["version"]
        for folder in SKILLS:
            self.assertIn('version: "%s"' % version, (folder / "SKILL.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
