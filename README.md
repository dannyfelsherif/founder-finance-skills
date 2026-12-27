# Founder finance skills

![A cash runway bar showing 8.6 months left, or 2.3 if the biggest customer leaves](assets/hero.png)

**Eight finance skills for founders and SMEs.** Add them to Claude, Codex, Cursor or any agent that supports [Agent Skills](https://agentskills.io), then ask your question in plain English.

They're for the questions you actually lie awake over. No spreadsheet needed, and a real calculator does the sums, so your AI isn't guessing.

## Install

**Any agent**

```bash
npx skills add dannyfelsherif/founder-finance-skills
```

**Claude Code**

```
/plugin install founder-finance --marketplace dannyfelsherif/founder-finance-skills
```

**Claude app:** zip any folder inside [`skills`](skills) and upload it in your skill settings. Each one works by itself.

## What you can ask

| Ask | Skill | Give it |
|---|---|---|
| How long until my money runs out? | [`cash-runway`](skills/cash-runway) | A bank export, or three numbers |
| Which week gets tight, and what if people pay late? | [`cash-forecast`](skills/cash-forecast) | What's coming in and going out |
| Can I afford to hire someone? | [`can-i-hire`](skills/can-i-hire) | Your cash and their pay |
| Am I charging enough? | [`price-check`](skills/price-check) | Your price, costs and customers |
| Who owes me money, and what do I say to them? | [`chase-invoices`](skills/chase-invoices) | An invoice export |
| What am I paying for that I shouldn't be? | [`find-wasted-spend`](skills/find-wasted-spend) | A bank or card export |
| What if my biggest customer left? | [`customer-risk`](skills/customer-risk) | A bank export |
| What do I tell my investors this month? | [`investor-update`](skills/investor-update) | A few months of numbers |

![A founder asks whether to raise prices and gets an answer with numbers](assets/demo.gif)

*A real answer from the `price-check` skill, shortened to fit.*

## Try it in two minutes

There's a made-up company in [`examples`](examples): Paper Boat Studio, a small design studio with one very big customer. Point your agent at it and ask:

> How long until my money runs out? Use examples/bank.csv. Today is 31 December 2026.

> What happens if I lose my biggest customer?

> Who owes me money, and what do I say to them? Use examples/invoices.csv.

Or run a calculator yourself, without any AI:

```bash
python3 skills/cash-runway/scripts/runway.py --bank examples/bank.csv --today 2026-12-31
```

## Why you can rely on the sums

- **A calculator does the maths.** Each skill has a small Python script, so the sums come out the same every time.
- **It stops when it isn't sure.** If 03/04 could be March or April, it asks. If a month is only half finished, it leaves it out.
- **It reads real bank files.** Money in and out in separate columns, newest first, brackets for minus, commas for decimals, and lines above the headings.
- **It shows its working.** Every skill explains the sum it used in plain words.
- **It's tested.** Run `python3 -m unittest discover tests`.

You'll need Python 3.9 or newer. There's nothing else to install.

## Your data

The scripts run where your agent runs. They never go online, and they don't save or send anything. Your AI provider will still see whatever you share with your agent, so check you're happy with that first.

Nothing here can move money, send a message or cancel anything. You do that part.

These skills help you see your numbers clearly. They aren't tax, legal or investment advice.

## Want it done for you?

These skills answer when you ask. **[Oak](https://app.meetoak.ai) does the work without being asked.**

Oak is an AI-native finance team for founders and SMEs. 20 AI agents sort your transactions, close your month and forecast your cash, on autopilot. It works with Xero, QuickBooks, Sage and FreeAgent, and you choose how much runs by itself.

It closes your first month free. **[Try for free now](https://app.meetoak.ai)**

*Oak makes this pack, and each report ends with a one-line credit. To remove it, empty `CREDIT` in `shared/books.py` and run `python3 tools/sync.py`.*

## Help make it better

Got a bank export it can't read, or a question it should answer? [Open an issue](../../issues) with the headings and a made-up row or two. Please don't post real bank data.

To change the code, edit `shared/books.py` or the skill itself, run `python3 tools/sync.py`, then run the tests.

MIT licence. Use it however you like.
