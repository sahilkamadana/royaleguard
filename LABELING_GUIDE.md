# Labeling Guide

I label 30 to 50 accounts by hand as **clear human**, **likely bot** or
**unsure**. These labels are my judgment, not official ground truth.

## Before I start

- The accounts are in random order: some the tool flagged and some it didn't. I
  don't know which are which.
- I don't look at scores or calculated features until every label is saved.
- I finish one account before moving to the next, and I don't change labels after
  seeing the scores.

## What I look at

- A chart of when the account played, by day and hour
- The list of battle times
- Decks used, wins and losses

Times are in UTC. I don't know where a player lives, so playing at a certain hour
is never suspicious by itself. What matters is whether they stop.

## Signs of a bot

Strong signs:
1. No break of several hours on most days
2. Games spaced almost evenly for long stretches
3. Nearly the same schedule every day, starting and stopping at the same times

Weak signs, which never count by themselves:
- Same deck every game
- A very high number of games
- A very high or very low win rate

## Signs of a human

- Long breaks on most days
- Uneven sessions, with some days busier than others
- Changing decks, or stopping for a while after losses

## How I decide

- **Likely bot:** at least two strong signs, and no clear signs of a human
- **Clear human:** no strong signs, and at least two signs of a human
- **Unsure:** anything else, or too little history to judge

When I'm torn, I choose unsure. I write one short reason for every label.

## Special cases

- One long day of grinding is not a bot sign. The pattern has to repeat.
- An account that never rests but has messy timing and changing decks could be
  shared by several people. I label it unsure.

## How the labels are used

Precision is the share of the top-flagged accounts that I labeled likely bot. I
report it two ways: leaving unsure accounts out, and counting them as misses.

## Limits

- The tool and I both look at timing and decks, so my labels are not fully
  independent evidence. Agreement does not prove an account is a bot.
- I am the only person labeling, and I can make mistakes.