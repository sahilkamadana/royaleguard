# 🛡️ RoyaleGuard

RoyaleGuard finds Clash Royale accounts that play in unusual patterns, explains
why each one stood out, and ranks them for a person to review. It applies the
same idea as security monitoring: collect activity logs, learn what normal looks
like, and flag what doesn't fit.

A high score means **unusual**, not proven bot.



https://github.com/user-attachments/assets/8d976a3e-c9e2-4cbf-b207-a581b8d99461





## Results

RoyaleGuard tracks 500 accounts. The first scored run covered the 464 that had
enough history. I then labeled 40 accounts by hand without seeing their scores:

| Group | Likely bot | Unsure | Clear human |
|---|---|---|---|
| Tool's top 20 | 0 | 18 | 2 |
| 20 random others | 0 | 3 | 17 |

- **It did not find a confirmed bot.** Precision for "likely bot" was 0%.
- **It did surface unusual accounts.** Most of its top 20 play nearly around the
  clock. Most of the random accounts were clearly human.
- The accounts that barely rest had messy timing and changing decks. They could be
  shared accounts, very dedicated players or careful bots. This data can't tell
  which.

## How it works

```text
Official API -> Collector -> SQLite -> Features -> Rules + Isolation Forest -> Dashboard
```

1. **Collect:** every 30 minutes, the collector asks the official Clash Royale API
   for each player's recent battles. It waits between requests, retries temporary
   errors and saves each battle once.
2. **Measure:** battles become numbers for each player, such as longest daily
   break, how even the time between games is, and how often they use one deck.
3. **Score:** half the score comes from rules a person can read. The other half
   comes from an Isolation Forest, a model that finds accounts unlike the rest.
4. **Explain:** every account shows the rules it matched.
5. **Review:** a Streamlit dashboard shows when an account plays, its time between
   matches and its deck history.

## Design choices

- **Polling every 30 minutes:** the API shows only recent battles (30 on my own
  account), so older ones are lost if we don't save them in time.
- **Rolling 24-hour windows:** splitting days at midnight can cut someone's sleep
  in half and hide a real break.
- **Skipping incomplete history:** old battles found only in an opponent's log are
  ignored, because they would look like huge breaks.
- **SQLite:** one file is enough for one laptop, with no server to run.

## Ethics and limitations

- It uses only public data from the official API and respects rate limits.
- The database doesn't store player names. Real tags and raw API data stay on my
  computer and never appear in this repo or the dashboard.
- The API doesn't show what happens inside a match, so the tool can't see how
  someone plays.
- **There is no ground truth.** The labels are one person's judgment. The tool and
  I both look at timing and decks, so they aren't independent evidence.
- An AI assistant helped me read some accounts and checked some labels against my
  guide. Some early "unsure" labels also relied on a screen that showed only the
  last 40 games, which could hide longer breaks.
- Two rules, "rarely stops" and "plays in more than 16 hours a day", overlap, so
  one habit can count twice.
- Accounts were scored after about two days of collection, over a holiday, when
  people may play more than usual.
- False positives are expected, especially dedicated players and shared accounts.

## What I would do next

- Merge the overlapping rules and test on a new set of labeled accounts
- Collect several weeks of data
- Have a second person label the same accounts

## Run it

You need Python 3.12 or newer and a free key from
[developer.clashroyale.com](https://developer.clashroyale.com). Each key works
only from the IP addresses you list.

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
cp .env.example .env   # then add your key and player tag
.venv/bin/python -m royaleguard.collector
```

After at least a day of collecting, open a second terminal:

```bash
.venv/bin/python -m scripts.build_features
.venv/bin/python -m scripts.score_players
.venv/bin/streamlit run dashboard.py
```

Run the tests with `.venv/bin/python -m pytest -q`. The labeling rules are in
[LABELING_GUIDE.md](LABELING_GUIDE.md).

**Built with:** Python, requests, SQLite, pandas, scikit-learn, Plotly, Streamlit
and pytest

---

RoyaleGuard is unofficial fan content and isn't endorsed by Supercell. See
[Supercell's Fan Content Policy](https://supercell.com/en/fan-content-policy/).
