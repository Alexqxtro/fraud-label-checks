# Fraud label checks

One duplicated fraud label adds a row to your join, and every fraud count after that is wrong. This script catches it before your tests or model run.

It checks that a transactions file and a label file match one to one: no repeated, empty, missing or orphan IDs, and no change in row count. Python 3.9 or later, no dependencies.

## Try it on synthetic data

Download the [free sample](https://www.ai-datasets.uk/fraud-dataset-sample) (500 synthetic transactions, no email needed), unzip it here, then run:

```
python check_labels.py FraudData_AI_Free_Sample/data/sample_transactions.csv FraudData_AI_Free_Sample/data/sample_labels.csv
```

All seven checks pass. Now copy one line of the label file, paste it at the end and run it again: two checks fail and the exit code is 1.

Testing fraud rules too? [10 payment-fraud QA rules](fraud-rules/README.md) list the exact transactions each rule should match in the same sample.

## Use it on your own files

```
python check_labels.py transactions.csv labels.csv --key payment_id
```

Your files stay on your machine. The exit code is 0 when all checks pass, 1 when one fails and 2 when a file cannot be read, so it works in CI.

## Why counting rows is not enough

If one label is missing and another is duplicated, the joined row count does not change. The tests include this case. Run them with `python -m unittest`.

## About the data

The sample is synthetic and contains more fraud than real payments do. Use it to test code, not to estimate fraud rates or model performance. It has its own evaluation licence and is not included here. We also sell the full 50,000-row dataset, [FraudData Starter](https://www.ai-datasets.uk/products/starter).
