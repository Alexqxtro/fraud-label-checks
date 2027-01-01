# 10 payment-fraud QA rules — expected results

Use the [official free sample ZIP](https://www.ai-datasets.uk/downloads/FraudData_AI_Free_Sample.zip), without unzipping it. Put it beside the two files below and run from that folder (Python 3.9+, standard library only):

```sh
python3 verify_rules.py FraudData_AI_Free_Sample.zip
```

- **rules_expected.csv**: one row per rule, including the exact formula, match count, complete sorted transaction-ID list (a JSON array in a CSV cell), and separate counts for fraud-labelled and non-fraud-labelled matches. R02 and R03 also list transactions exactly on the inclusive threshold.
- **verify_rules.py** recalculates ID membership and label counts from the ZIP and compares them with the CSV. Exit **0** = all match; **1** = a result differs or an input is invalid; **2** = a required file or ZIP member is missing. To use a different expected CSV, pass its path as the second argument.

Thresholds are literal: `>=` and `<=` include equality. For R05, a blank `avg_user_amount_30d` makes the rule inapplicable; it is not replaced with zero. Only fields marked **Yes** in the sample data dictionary are used to match rules. Transaction IDs identify results; fraud labels are joined only to summarize the matches.

The 500 transactions are synthetic and deliberately fraud-enriched. Rule counts may overlap; these are QA expectations, **not estimates of real-world fraud or detection performance**. The rule thresholds are exercise fixtures, not production recommendations.

A rule that matches no labelled fraud has not failed; the fixture checks the rule's output, not its accuracy.
