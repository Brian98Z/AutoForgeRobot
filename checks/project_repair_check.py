"""Exercise the editor on two files and across all orderings of three disjoint edits."""
from itertools import permutations
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'autoforge'))
from project_repair import apply_edits


def main():
    originals = {'one.py': '左\r\n中\r\n右'.encode(), 'two.py': b'x'}
    edits = [dict(path='one.py', old='左\n', new='中\n'), dict(path='one.py', old='中\n', new=''),
             dict(path='two.py', old='x', new='changed')]
    for order in permutations(edits):
        assert apply_edits(originals, list(order)) == {'one.py': '中\r\n右'.encode(), 'two.py': b'changed'}
    assert originals == {'one.py': '左\r\n中\r\n右'.encode(), 'two.py': b'x'}
    print('PASS: six edit orderings, two files, UTF-8 and CRLF preserved; parent unchanged')


if __name__ == '__main__':
    main()
