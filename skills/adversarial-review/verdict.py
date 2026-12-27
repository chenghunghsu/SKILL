"""Evaluate already checked, independent reports for one claim. Never grant authorization."""
import argparse
import json
import sys

ROLES = {'skeptic', 'red-team', 'simplifier'}
SEVERITY = {'BLOCK': 'high', 'UNVERIFIED': 'unknown', 'SUGGESTION': 'low', 'PASS': 'none'}
FIELDS = {'role', 'verdict', 'severity', 'evidence', 'impact', 'action', 'unverified'}


def unique_fields(pairs):
    data = dict(pairs)
    if len(data) != len(pairs):
        raise ValueError('Duplicate report field')
    return data


def valid(report):
    if not isinstance(report, dict) or set(report) != FIELDS:
        return False
    if any(not isinstance(value, str) for value in report.values()):
        return False
    verdict = report['verdict']
    return (report['role'] in ROLES and SEVERITY.get(verdict) == report['severity']
            and all(report[k].strip() for k in ('evidence', 'impact', 'action'))
            and bool(report['unverified'].strip()) == (verdict == 'UNVERIFIED'))


def decide(reports):
    if not isinstance(reports, list):
        return 'UNVERIFIED'
    usable = [r for r in reports if valid(r)]
    results = {r['verdict'] for r in usable}
    if 'BLOCK' in results:
        return 'BLOCK'
    if (len(reports) != len(ROLES) or {r['role'] for r in usable} != ROLES
            or 'UNVERIFIED' in results):
        return 'UNVERIFIED'
    return 'SUGGESTION' if 'SUGGESTION' in results else 'PASS'


def evaluate(rounds, *, two_rounds):
    if not isinstance(rounds, list) or not rounds:
        return 'UNVERIFIED'
    latest = decide(rounds[-1])
    if not two_rounds or latest in ('BLOCK', 'UNVERIFIED'):
        return latest
    previous = decide(rounds[-2]) if len(rounds) >= 2 else 'UNVERIFIED'
    if previous in ('BLOCK', 'UNVERIFIED'):
        return 'UNVERIFIED'
    # Each reviewer must identify a fresh check, even if the verdict stays the same.
    prior = {r['role']: r['evidence'].strip() for r in rounds[-2]}
    if any(prior[r['role']] == r['evidence'].strip() for r in rounds[-1]):
        return 'UNVERIFIED'
    return 'SUGGESTION' if 'SUGGESTION' in (previous, latest) else 'PASS'


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--rounds', type=int, choices=(1, 2), required=True)
    args = parser.parse_args()
    try:
        history = json.load(sys.stdin.buffer, object_pairs_hook=unique_fields)
        result = evaluate(history, two_rounds=args.rounds == 2)
    except (ValueError, RecursionError):
        result = 'UNVERIFIED'
    print(result)
    sys.exit({'BLOCK': 1, 'UNVERIFIED': 2}.get(result, 0))
