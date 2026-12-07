# Research diary: I asked the wrong question, and then I tested the right one

*First draft of one video script, for LinkedIn, RedNote and others. Numbers in Part 4 are copied from the first run: `experiments/20261205T105707Z/results.csv`. This is research, not investment advice.*

Suggested length: 6–7 minutes. For a 60–90 second RedNote cut, use the hook, Part 3, the one-line result in Part 4, the first two bullets of Part 5, and the closing.

## Hook

"I spent weeks building a market regime detector. The backtest said it doesn't beat the S&P 500. Then I tested whether a model can predict the next regime. It can't, at least not yet. Here's why I'm still not discouraged."

## Part 1: The original idea

- "I followed a book on trading global macro markets. I picked a group of macro and market data and smoothed it into features. The goal was to map out the current market regime."
- "My first question was simple. If I detect the regime and rotate into the best-performing assets for that regime, can I beat simple index tracking?"
- "Result: no. It did not outperform the S&P 500. But the maximum drawdown was lower."

## Part 2: Letting a model find the regimes

- "Next I tried the classic unsupervised approach, a hidden Markov model. I don't label the regimes. The model clusters the observable data into hidden states on its own."
- "It learns a transition matrix, which gives the chance of staying in a regime or moving to another one. It also learns what the data looks like inside each regime."
- "My second question was this: if I detect a structural shift one month ahead, can I manage downside risk and grow capital better? I also tested holding the top 3 assets in each detected regime."
- "Result: no improvement."

## Part 3: The doubt, and the realization

- "At this point I felt I was asking vague questions and didn't know what I was doing."
- "So I went back to the public research and asked why people study market regimes at all. The main reason is risk management. Asset allocation comes second."
- "A strategy makes money when it has an edge in predicting price. My pipeline was: data, then features, then regime, then a long-run summary of asset behaviour, then buy and sell. That is a long chain, and every link adds noise."
- "A more direct test would be to predict one asset's move, trade it, and compare against simply holding that asset over the same period."
- "So why does regime detection matter? Because nobody wants to lose half their capital in one trade. A regime model doesn't have to predict price direction. It only has to warn me early enough to cut risk, for example by moving into cash or bonds before a big drawdown."
- "So my work wasn't useless. I had been asking the wrong question."

## Part 4: The first strict test

**The new question.**
"Using only what I know today, can a model predict which market regime we will be in 21 trading days from now, better than simply assuming the regime stays the same?"

**What I changed in the setup.**
- *The label.* "Before, I labelled each day by whether volatility went up or down. Now I use the regime from my own rule-based detector, built from the book's growth, inflation and stress logic. It is sealed. I only read it and never touch it."
- *The target.* "Today's regime is not the target, because it is already computed from the same data I feed the model. The target is the regime 21 trading days later."
- *The benchmark.* "The regime stays the same as today. I call it persistence."
- *The inputs.* "My 10 smoothed features, today's regime and how many days it has lasted."
- *The models.* "Logistic regression, a shallow decision tree, a random forest and gradient-boosted trees. One fixed setting each. No tuning, so I can't quietly tune my way to a good result."
- *The test.* "I retrain every quarter and only use past data that was already known. If a model's error is not clearly lower than persistence, I don't claim an improvement."

**What I expected.**
"I assumed persistence would be hard to beat, because my detector waits five days before switching regimes. I wrote that down before running the test."

**What I found.**
"I scored 2,970 trading days, from October 2014 to October 2026."

| Method | Accuracy | Balanced accuracy | Changes flagged | False alarms | Holm-adjusted p-value |
|---|---:|---:|---:|---:|---:|
| Persistence (same as today) | 54.2% | 49.4% | 0.0% | 0.0% | — |
| Logistic regression | 49.6% | 47.9% | 53.6% | 38.8% | 1.00 |
| Decision tree | 45.1% | 39.0% | 50.4% | 39.0% | 1.00 |
| Random forest | 54.0% | 45.6% | 41.5% | 20.2% | 1.00 |
| Boosted trees | 50.9% | 45.3% | 51.4% | 32.3% | 1.00 |

"Changes flagged" means: of the days where the regime really did change within 21 days, how often the model said "it will change". "False alarms" means: of the days where it stayed the same, how often the model wrongly said "change".

"The average loss difference against persistence was positive for all four models: logistic +0.046, tree +0.091, forest +0.002, boosting +0.033. Positive means more mistakes than persistence. All upper bounds were above zero. The answer was the same with 21-day and 126-day blocks."

**What it means.**
1. "I could not reject the null hypothesis for any model. None of the four beat 'the regime stays the same'. The random forest ties it on accuracy, 54.0% against 54.2%. The other three are worse."
2. "My expectation was wrong. Persistence isn't strong. My regimes switch about every 35 trading days, and on 45% of days the regime 21 days later is different. Persistence is right only 54% of the time. The benchmark is weak, and the models still failed to beat it."
3. "The models are noisy, not smart. They raise alarms on 20% to 39% of calm days and still miss many real changes."
4. "The results swing a lot by year. Boosted trees were wrong 98% of the time in 2014 and 23% of the time in 2017. I can't trust a model like that."
5. "Some regimes are harder than others. For stagflation and late recession, most models did worse than persistence, and those are the regimes I care about for downside risk."

**What this does not say.**
- "It doesn't say regimes are useless. It says that with these inputs, these four models and this 21-day horizon, I could not predict a regime change better than doing nothing."
- "It's exploratory. I've looked at this history many times, so even a good result would not have been proof."
- "It says nothing yet about drawdowns or trading. I haven't tested whether the regimes I flag are actually the bad ones."
- "The logistic regression printed numerical warnings, probably because a rare regime showed up in the test period but not in training. I haven't investigated it yet. It doesn't change the conclusion."

## Part 5: The challenge

Full rules in `CHALLENGE_PROPOSAL.md`.

- "I tried five methods. None is statistically significant. I want to use a model that works, so I'm asking for help."
- "The task is frozen. Predict the regime 21 trading days ahead, and beat 'nothing changes'. The data, my first run and the scoring code are public. Link below."
- "The catch is overfitting. This history has been looked at many times, so a good score on it proves little. So there are three layers. Build on 2008 to 2019. I hold back the labels for 2020 to 2026 and score your frozen model. The real test is the next six months, on labels that don't exist yet."
- "Three submissions each. You tell me how many versions you tried, and I adjust for it."
- "Different questions are welcome too: will the regime change, will stress switch on, a different horizon. Declare it before you see the score."
- "'It can't be done, and here is why' is a valid answer. I'll credit it."
- "I'll be honest about the limits. There are few regime episodes, so even a real edge may not show up. And the label is my own rule-based detector, not the truth."

## Closing

"I'm a little disappointed, but not discouraged. I have a clean, strict test with no tuning and no look-ahead, and the answer is 'no'. That's a real answer. Now I'd like to find out whether it stays 'no' with more minds on it. If you can build a better model that doesn't overfit, tell me. I really do want to use it. The link is in the description. If you'd rather watch, follow along for honest results, including the next one: does a stress warning actually come before a big drawdown?"
