"""Evaluate parent-relative batch edits; the proposal cannot edit this oracle."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'autoforge'))
from project_repair import apply_edits


def observe(source, pairs):
    originals = {'demo.py': source.encode()}
    edits = [dict(path='demo.py', old=old, new=new) for old, new in pairs]
    try:
        return apply_edits(originals, edits)['demo.py'].decode()
    except ValueError:
        return 'REFUSED'


def main():
    swap = [('alpha', 'beta'), ('beta', 'alpha')]
    cases = []
    for label, source, edits, expected in [
        ('swap', 'alpha beta', swap, 'beta alpha'),
        ('swap reversed', 'alpha beta', swap[::-1], 'beta alpha'),
        ('replacement creates later anchor', 'abc', [('a','x'), ('x','y')], 'REFUSED'),
        ('overlapping parent ranges', 'abc', [('ab','a'), ('bc','z')], 'REFUSED'),
        ('ambiguous overlapping match', 'aaa', [('aa','z')], 'REFUSED'),
        ('adjacent, different lengths', 'hi!', [('hi','hello'), ('!','?')], 'hello?'),
        ('ambiguous separate matches', 'aba', [('a','z')], 'REFUSED'),
    ]:
        cases.append(dict(case=label, expected=expected, observed=observe(source, edits)))
    for label, entry in [('missing replacement', {'path':'demo.py','old':'a'}),
                         ('non-object entry', None), ('non-string path', {'path':[], 'old':'a', 'new':'b'})]:
        try:
            apply_edits({'demo.py':b'a'}, [entry]); observed = 'ACCEPTED'
        except ValueError:
            observed = 'REFUSED'
        except (KeyError, TypeError) as error:
            observed = type(error).__name__
        cases.append(dict(case=label, expected='REFUSED', observed=observed))
    print(json.dumps({'function':'apply_edits', 'edge':'Proposal entries must be objects with string path, old and new. Reject malformed entries with ValueError so the repair loop can retry, not KeyError/TypeError. Keep unique non-overlapping parent-relative edits and unchanged parent bytes.', 'cases':cases}))
    return int(any(c['observed'] != c['expected'] for c in cases))


if __name__ == '__main__':
    raise SystemExit(main())
