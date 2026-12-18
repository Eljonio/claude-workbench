---
name: event-chains
description: Build a checked chain "event → consequences → where the money goes" for markets (stocks, crypto, commodities) and business decisions. Links go through a mechanism (who wins, who is forced to buy or sell), every link gets five checks (who is on the other side, already priced in, time frame, market regime, same bet), the chain is tested on the event itself and on the history of similar events, and the forecast is written into a journal before the outcome. Use when the user brings a news item or an event and asks "what will this affect / where will the money go", when reviewing trading ideas, and before any market forecast.
---

# Event chains

Last updated: **2026-12-18**

Event → chain of links → forecast written down **before** the outcome → check against data → one-line lesson.
The user brings the event and their own links; the agent checks the facts, adds the links nobody sees, runs the five
checks as questions and does the numbers. A disputed link is settled by data, not by confidence.

## The main principle

**A chain is worth something only if its last link is a participant who is *forced* to buy or sell, and the date when
they will do it.** "Who benefits from the news" is not an edge: in one test on 18,667 cases, companies in the same
industry reacted on the day of the event and showed nothing over the next 1–20 days. The edge is in the schedule of
other people's forced actions, which few people read.

**Who acts, and when.** Algorithms: seconds. Traders: minutes to hours. Analysts: the next day. Funds: days. Retail
(news, YouTube): days to weeks. On a schedule, whatever the price: index funds (rebalancing dates), insiders after an
IPO (lock-up expiry, dates in the prospectus), IPO underwriters (over-allotment option and 30-day price support),
exchange users on a delisting, tax-loss selling in December.

**Three steps.** Step 1, the obvious winner: priced in within seconds. Step 2, peers and suppliers: priced in the same
day. Step 3, the schedule of forced actions: here you can be early, because the date is known in advance and the crowd
looks at it at the last moment. Think for each type: the investor (believes in the thing, holds for months), the
speculator (chases movement, sees one price level), the forced seller or buyer (chooses neither price nor day).

**Where to find the schedule.** IPO prospectuses on sec.gov (read the lock-up section in full; the press rarely
repeats the dates), index provider notices (MSCI, FTSE Russell, Nasdaq, S&P), exchange announcements about delistings
and monitoring tags, the central bank and earnings calendars.

## Steps

1. **The event is a fact, not a rumour.** Primary source, date, numbers. A headline like "lab makes gold with fusion"
   may turn out to be one private startup's claim, volume undisclosed, not independently verified.
2. **Links through a mechanism.** Each link: "A → B, because <who moves money and why>". The mechanism is about
   specific people and companies: who wins, who loses, who is **forced** to buy or sell (index rules, margin calls, an
   IPO pulling in cash, companies changing suppliers, a regulator banning something). "The market will decide that…"
   is not a mechanism.
3. **Five checks for every link:**
   - **Who is on the other side?** Every sale is someone's purchase. Money doesn't "leave" a stock; it changes owner,
     and the price falls because sellers are in more of a hurry. Money really leaves the market through IPOs and
     placements, fund outflows and margin calls; it comes back through buybacks and dividends.
   - **Already priced in?** If the link is visible from the headline, someone bought it before you. The chance is in
     the second or third link, which isn't obvious, or in speed.
   - **What time frame?** Minutes (news), days (panic, rebound), months (rotation between sectors, revenue in reports),
     years (technology). Match it to the horizon you trade: a day trader can't play a chain that takes years.
   - **What regime?** In a panic everything falls together and money hides in bonds and cash. Rotation between sectors
     happens in calm markets.
   - **Same bet?** Assets on one theme (for AI: chips, copper, uranium, power) fall *with* the leader, not instead of it.
4. **Sign, size and the reverse chain.** Plus or minus, order of magnitude, and what could produce the opposite effect
   (an AI lab that is a large buyer of a chipmaker's products: its successful IPO can be a plus for the chipmaker, not
   a minus).
5. **Check with data.** (a) What happened on this event: a table of price changes over the window, before → after.
   (b) The history of similar events: how many, average effect, spread, in both halves of the history. Write the test
   rules down before running it (a pre-registration file). Fewer than about 20 events: the conclusion is "we don't
   know", not "it works".
6. **Forecast into the journal before the outcome**: what, how much, by which date, why. On the date, compare and
   write the lesson in one line.

## Journal entry format

```
No. · date · event (source)
Links: A → B (mechanism) → C (mechanism)
Checks: other side / priced in / time frame / regime / same bet
Reverse chain: …
Forecast: asset, direction, size, check date   (or "retro check" if the outcome is already known)
Result: what happened, lesson
```

Keep the journal as a note in memory (for example `project/event_chains_journal.md`), newest on top.

## Results from one round of measurements (check before relying on them)

- Crypto: on a day when BTC falls 3 %, about 92 % of coins are down; BTC alone explains about 36 % of a coin's daily move.
- Direction after a drop is guessed right 55–58 % of the time, but the move is about the size of the trading fees.
- US stocks, 1,500 names, 2010–2026, rules written before the run: peers after a ±10 % move of one company show nothing
  after the event day; the bounce after −15 % in a week is +1.3…2.1 % over 20 days, up 53–57 % of the time (overstated);
  **large IPOs in the 40 trading days before lock-up expiry: −12 % against the market (t ≈ −4.8, up only 25 % of the
  time), +2 % on the expiry day, nothing after** — but it did not work in 2023–24, and the tail against a short
  reached +90 %.
- A lesson about method: a list of events "from memory" overstated how sharp the effect was. Re-check on a full list
  picked by an objective rule.
- In the literature, not checked here (check before relying on them): suppliers lag news about their large customers
  (Cohen & Frazzini 2008), monthly industry momentum (Moskowitz & Grinblatt 1999), a new player's IPO weighs on its
  competitors' stock (Hsu, Reed & Rocholl 2010).

## Tools

- Prices: `yfinance` for stocks and ETFs; exchange APIs for crypto candles.
- New concepts are explained as: what it is → without it / with it → why it matters.
