"""A producer's JSON whitespace must not change verify()'s per-check verdict."""
import json
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'autoforge'))
import application_capabilities as capabilities


def main():
    producer = 'application_project_check.py'
    # This registered check exercises actual project transactions and emits indented JSON.
    with patch.object(capabilities, 'CHECKS', [(producer, 'project transactions')]):
        row, = capabilities.verify()['checks']
    actual = json.loads(row['evidence'])
    if row['exit_code'] != 0 or actual.get('status') != 'PASS':
        raise RuntimeError('project check did not produce a successful reference report')
    observations = [{'case': producer, 'expected': actual['status'], 'observed': row['status'],
                     'stdout_lines': len(row['evidence'].splitlines()), 'parsed_markers': row['reported_statuses']}]
    # Real processes, controlled output. Also protect the existing log+JSON-line protocol.
    with tempfile.TemporaryDirectory() as td:
        path = Path(td) / 'producer.py'
        for case, text, rc, expected in [
            ('compact', '{"status":"PASS"}', 0, 'PASS'),
            ('progress', 'started\n{"status":"PASS"}', 0, 'PASS'),
            ('failure', json.dumps({'status':'FAIL'}, indent=2), 0, 'FAIL'),
            ('blocked', json.dumps({'status':'BLOCKED'}, indent=2), 0, 'BLOCKED'),
            ('unexercised subcheck', '{"status":"PASS","runtime":"NOT_EXERCISED"}', 0, 'BLOCKED'),
            ('unsupported subcheck', '{"status":"PASS","runtime":"UNSUPPORTED"}', 0, 'BLOCKED'),
            ('note is not a verdict', '{"status":"PASS","note":"UNSUPPORTED"}', 0, 'PASS'),
            ('limitations are not verdicts', '{"status":"PASS","limitations":["NOT_TESTED"]}', 0, 'PASS'),
            ('failure with informational note', '{"status":"FAIL","note":"BLOCKED"}', 0, 'FAIL'),
            ('legacy deployment verdict', '{"status":"PASS","deployment_runtime":"NOT_TESTED"}', 0, 'BLOCKED'),
            ('release execution verdict', '{"status":"PASS","candidate_execution":"NOT_RUN"}', 0, 'BLOCKED'),
            ('release smoke verdict', '{"status":"PASS","deployment_smoke":"NOT_TESTED"}', 0, 'BLOCKED'),
            ('nested explicit verdict', '{"status":"PASS","items":[{"status":"UNSUPPORTED"}]}', 0, 'BLOCKED'),
            ('exit-code', '{"status":"PASS"}', 1, 'FAIL'),
            ('no-evidence', 'finished', 0, 'BLOCKED'),
        ]:
            path.write_text(f'print({text!r})\nraise SystemExit({rc})\n', encoding='utf-8')
            with patch.object(capabilities, 'CHECKS_DIR', path.parent), patch.object(capabilities, 'CHECKS', [(path.name, case)]):
                row, = capabilities.verify()['checks']
            observations.append({'case':case, 'expected':expected, 'observed':row['status'],
                                 'stdout_lines': len(text.splitlines()), 'parsed_markers': row['reported_statuses']})
    print(json.dumps({'function':'verify', 'edge':'Check stdout (whole JSON or progress-prefixed compact JSON) -> per-check verdict. Free-text note and limitations fields are informational, never verdicts. Preserve explicit blockers, nested status and legacy capability fields such as deployment_runtime, container_acceptance and host_install.',
                      'cases':observations}, separators=(',', ':')))
    return int(any(c['expected'] != c['observed'] for c in observations))


if __name__ == '__main__':
    raise SystemExit(main())
