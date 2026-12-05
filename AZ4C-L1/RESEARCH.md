# Forecasting the canteen's daily demand

## What the orders showed

The generated dataset had 3,028 clean orders over 56 calendar days. Wednesdays averaged 121.9 portions across
the menu and Sundays averaged 22.2. Total daily demand averaged 79.7 portions in the first two weeks and 90.7
in the last two. That made both the weekday pattern and a possible trend worth testing.

## How the methods were compared

The last seven days, August 28 through September 3, 2026, were held back. For each method, only orders through
August 27 were available when making those predictions. The error is mean absolute error (`mae()`), in portions
per day per item. A day or item with no sales contributes zero actual portions. Three earlier seven-day windows
were also evaluated by training on dates strictly before each window.

| Method | How it predicts each item | Final week MAE | Mean MAE across three earlier weeks |
| --- | --- | ---: | ---: |
| Last week's same day | Reuse sales from seven days before each target date | 3.796 | 3.793 |
| Same-weekday average | Average all historical sales for that item on the target weekday | **3.143** | **2.881** |
| Same-weekday average with trend | Adjust the weekday average using a per-item linear slope estimated across matching weekdays | 3.214 | 3.061 |

## Choice

The same-weekday average had the lowest MAE in each of the four weeks. Its error on the held-back week was
17.2% lower than last week's same-day baseline. Averaging several Wednesdays, for example, is less sensitive
to a single unusually busy Wednesday. For dates beyond the end of the dataset, the forecast uses all observed
weeks, rounds to whole portions, and uses the item's overall historical average when a weekday has no history.

Run `python evaluate_forecast.py` after generating the orders to reproduce the table. With more data, compare
weekday averages that account for closures, holidays, and exam weeks, and check how often stockouts limit
observed sales.
