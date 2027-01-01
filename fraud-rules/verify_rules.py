#!/usr/bin/env python3
"""Verify frozen synthetic payment QA fixtures using Python 3.9+."""
import argparse
import ast
import csv
import io
import json
import sys
import zipfile
from decimal import Decimal, InvalidOperation
from pathlib import Path

RULES = (
    ("R01", "New device at night with billing-country mismatch",
     "Flag a night payment from a new device when the billing country does not match.",
     "is_night == 1 and is_new_device == 1 and billing_country_match == 0", ""),
    ("R02", "Online payment after failed logins",
     "Flag a web or mobile-app payment after at least three failed logins in the past hour.",
     "channel in ('Web', 'Mobile App') and failed_logins_1h >= 3",
     "channel in ('Web', 'Mobile App') and failed_logins_1h == 3"),
    ("R03", "High 24-hour transaction velocity",
     "Flag a user with at least four strictly earlier transactions in the previous 24 hours.",
     "velocity_24h >= 4", "velocity_24h == 4"),
    ("R04", "Recent account with material payment",
     "Flag a payment of at least EUR 100 when the account age is at most 30 days.",
     "account_age_days <= 30 and amount_eur >= 100", ""),
    ("R05", "Amount at least triple the 30-day average",
     "Flag a payment at least triple the prior 30-day mean; a blank mean makes the rule inapplicable.",
     "avg_user_amount_30d is not None and amount_eur >= 3 * avg_user_amount_30d", ""),
    ("R06", "New device with prior chargeback",
     "Flag a new-device payment where at least one prior chargeback is recorded.",
     "is_new_device == 1 and chargeback_history_count >= 1", ""),
    ("R07", "Online payment of at least EUR 100 without CVV",
     "Flag a web or mobile-app payment of at least EUR 100 when no CVV is provided.",
     "channel in ('Web', 'Mobile App') and is_cvv_provided == 0 and amount_eur >= 100", ""),
    ("R08", "High-value payment",
     "Flag a payment of at least EUR 500.",
     "amount_eur >= 500", ""),
    ("R09", "High-value electronics purchase",
     "Flag an electronics payment of at least EUR 250.",
     "merchant_category == 'Electronics' and amount_eur >= 250", ""),
    ("R10", "Billing-country and shipping-address mismatch",
     "Flag a payment with both a billing-country mismatch and a shipping-address mismatch.",
     "billing_country_match == 0 and shipping_address_match == 0", ""),
)
FIELDS = (
    "rule_id", "name", "summary", "formula", "matched_count",
    "fraud_label_count", "nonfraud_label_count", "transaction_ids",
    "boundary_formula", "boundary_count", "boundary_transaction_ids",
)
EXCLUDE = {"is_fraud", "fraud_type", "label_available_at", "3d_secure_status", "authorization_status"}
CATEGORICAL = {"channel", "merchant_category"}


def read_member(z, basename):
    names = [name for name in z.namelist() if name.split("/")[-1] == basename]
    if not names:
        raise FileNotFoundError(f"{z.filename}: archive member {basename}")
    if len(names) != 1:
        raise ValueError(f"{basename}: duplicate archive members")
    with z.open(names[0]) as member, io.TextIOWrapper(member, encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def indexed(rows):
    by_id = {}
    for row in rows:
        key = row["transaction_id"]
        if not key or key in by_id:
            raise ValueError("empty or duplicate transaction_id")
        by_id[key] = row
    return by_id


class ExactDecimals(ast.NodeTransformer):
    def __init__(self, formula):
        self.formula = formula

    def visit_Constant(self, node):
        if type(node.value) is float:
            literal = ast.get_source_segment(self.formula, node)
            return ast.copy_location(
                ast.Call(ast.Name("_D", ast.Load()), [ast.Constant(literal)], []), node
            )
        return node


def compile_formula(formula, eligible):
    tree = ast.parse(formula, mode="eval")
    columns = {node.id for node in ast.walk(tree) if isinstance(node, ast.Name)}
    if not columns <= eligible:
        raise ValueError(f"disallowed rule fields: {sorted(columns - eligible)}")
    if any(isinstance(node, (ast.Call, ast.Attribute, ast.Subscript)) for node in ast.walk(tree)):
        raise ValueError("invalid built-in formula")
    tree = ast.fix_missing_locations(ExactDecimals(formula).visit(tree))
    return compile(tree, "<built-in rule>", "eval"), columns


def outcomes(sample):
    with zipfile.ZipFile(sample) as z:
        dictionary = read_member(z, "data_dictionary.csv")
        transactions = indexed(read_member(z, "sample_transactions.csv"))
        labels = indexed(read_member(z, "sample_labels.csv"))
    if len(transactions) != 500 or transactions.keys() != labels.keys():
        raise ValueError("expected 500 one-to-one transaction and label IDs")
    eligible = {r["column"] for r in dictionary
                if r["predictor_use"].split(":", 1)[0].strip() == "Yes"} - EXCLUDE

    def matches(formula):
        code, columns = compile_formula(formula, eligible)
        hits = []
        for txn_id, row in transactions.items():
            env = {}
            for key in columns:
                value = row[key]
                if key in CATEGORICAL:
                    env[key] = value
                elif key == "avg_user_amount_30d" and value.strip() == "":
                    env[key] = None
                else:
                    env[key] = Decimal(value)
                    if not env[key].is_finite():
                        raise ValueError(f"{key}: non-finite numeric value")
            # Only expressions defined in this script are compiled, never CSV text.
            if eval(code, {"__builtins__": {}, "_D": Decimal}, env):
                hits.append(txn_id)
        return sorted(hits)

    # Compute membership without using labels, then cross-tabulate separately.
    membership = [(rule, matches(rule[3]), matches(rule[4]) if rule[4] else [])
                  for rule in RULES]
    truth = {key: row["is_fraud"] for key, row in labels.items()}
    if not set(truth.values()) <= {"0", "1"}:
        raise ValueError("expected binary fraud labels")
    for (rid, name, summary, formula, boundary), ids, edge in membership:
        if not set(edge) <= set(ids):
            raise ValueError(f"{rid}: boundary match outside rule")
        fraud = sum(truth[i] == "1" for i in ids)
        yield dict(zip(FIELDS, (
            rid, name, summary, formula, str(len(ids)), str(fraud),
            str(len(ids) - fraud), json.dumps(ids, separators=(",", ":")),
            boundary, str(len(edge)) if boundary else "",
            json.dumps(edge, separators=(",", ":")) if boundary else "",
        )))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sample_zip", type=Path)
    parser.add_argument("expected_csv", type=Path, nargs="?",
                        default=Path(__file__).with_name("rules_expected.csv"))
    args = parser.parse_args(argv)
    try:
        for path in (args.sample_zip, args.expected_csv):
            if not path.is_file():
                raise FileNotFoundError(path)
        with args.expected_csv.open(encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            if tuple(reader.fieldnames or ()) != FIELDS:
                raise ValueError("unexpected expected-CSV header")
            expected = list(reader)
        actual = list(outcomes(args.sample_zip))
        ok = len(expected) == len(actual)
        if not ok:
            print(f"Mismatch: expected CSV has {len(expected)} rule rows, need {len(actual)}",
                  file=sys.stderr)
        for saved, computed in zip(expected, actual):
            fields = [k for k in FIELDS if saved.get(k) != computed[k]]
            if set(saved) != set(FIELDS):
                fields.append("CSV columns")
            if fields:
                print(f"{computed['rule_id']} mismatch: {', '.join(fields)}", file=sys.stderr)
                ok = False
        if not ok:
            return 1
        print("PASS: 10 rules, matching transaction IDs, label counts and boundary results")
        return 0
    except FileNotFoundError as e:
        print(f"Missing file: {e}", file=sys.stderr)
        return 2
    except (OSError, ValueError, KeyError, TypeError, InvalidOperation, csv.Error, zipfile.BadZipFile) as e:
        print(f"Verification failed: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
