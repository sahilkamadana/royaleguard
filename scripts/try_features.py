"""Try the timing features on two made-up players."""

import random
from datetime import datetime, timedelta, timezone

from royaleguard.features import (
    coefficient_of_variation,
    gaps_in_minutes,
    longest_break_hours,
    session_gaps,
)

random.seed(1)  # same made-up data every time
start = datetime(2026, 1, 1, tzinfo=timezone.utc)
end = start + timedelta(days=3)

# Bot: one battle every 5 minutes, day and night
bot = [start + timedelta(minutes=5 * i) for i in range(3 * 24 * 12)]

# Human: a few sessions a day, uneven gaps, nothing overnight
human = []
for day in range(3):
    for hour in (9, 13, 20):
        time = start + timedelta(days=day, hours=hour)
        for _ in range(random.randint(3, 8)):
            human.append(time)
            time += timedelta(minutes=random.uniform(3, 15))

for name, times in (("Bot", bot), ("Human", human)):
    gaps = gaps_in_minutes(times)
    print(name)
    print("  battles:", len(times))
    print("  longest break (hours):", round(longest_break_hours(times, start, end), 1))
    print("  unevenness, all gaps:", round(coefficient_of_variation(gaps), 2))
    print("  unevenness, in session:", round(coefficient_of_variation(session_gaps(gaps)), 2))