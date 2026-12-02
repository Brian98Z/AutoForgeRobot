"""Repair one AutoForge source module against an operator-supplied JSONL probe in Docker."""
import argparse
import difflib
import json
import os
from pathlib import Path
import sys
import tempfile

import application_builder as builder
import application_checkpoint as checkpoint
import application_proposer as proposer
import applications

MODULES = Path(__file__).resolve().parent
ROOT = MODULES.parent


def run(task, image, rounds, apply, output, report):
    spec = json.loads((task / 'task.json').read_bytes())
    name = applications._validate_path(spec['module'])
    if Path(name).name != name or not name.endswith('.py') or name == 'main.py':
        raise ValueError('task must name a single controller module other than the probe main.py')
    target = MODULES / name
    checkpoint.regular_chain(target)
    original = target.read_bytes()
    probe = (task / 'main.py').read_bytes()
    contract_bytes = (task / 'contract.json').read_bytes()
    contract = json.loads(contract_bytes)
    info = builder.preflight('docker', image)
    requirement = applications._request_payload({'schema': 1, 'goal': spec['goal'], 'references': []})
    candidate = {**requirement, 'files': [{'path': name, 'content': original.decode('utf-8')}]}
    report.update(module=name, original_sha256=checkpoint.digest(original), image=info['image_id'],
                  goal=spec['goal'], probe_sha256=checkpoint.digest(probe), contract_sha256=checkpoint.digest(contract_bytes))
    seen = set()
    for turn in range(rounds + 1):
        content = candidate['files'][0]['content'].encode('utf-8')
        digest = checkpoint.digest(content)
        if digest in seen:
            report['reason'] = 'repeated candidate'; return
        seen.add(digest)
        staged = applications.stage_candidate({**candidate, 'files': [*candidate['files'],
            {'path': 'main.py', 'content': probe.decode('utf-8')}]}, output / f'revision-{turn}')
        manifest = json.loads(Path(staged['manifest']).read_bytes())
        verdict = builder.build({'schema': 1, 'candidate_sha256': staged['candidate_sha256'],
                                 'workspace_manifest': manifest}, contract, 'docker', image, info)
        applications._verify_staged_files(Path(staged['directory']), manifest)
        passed = verdict['build_pass'] and verdict['test_pass']
        report['revisions'].append({'sha256': digest, 'status': 'PASS' if passed else 'FAIL', 'validator': verdict})
        if passed:
            if turn:
                diff = difflib.unified_diff(original.decode().splitlines(True), content.decode().splitlines(True),
                                            fromfile=f'a/autoforge/{name}', tofile=f'b/autoforge/{name}')
                (output / 'change.diff').write_bytes(''.join(diff).encode())
                if apply:
                    checkpoint.regular_chain(target)
                    if target.read_bytes() != original:
                        raise ValueError('source changed during run; candidate not applied')
                    checkpoint._atomic(target, content)
                    report['applied'] = True
            report.update(status='PASS', reason='verified change' if turn else 'already passes'); return
        if turn == rounds:
            report['reason'] = 'round limit'; return
        report['model_calls'] += 1
        candidate = proposer._request(proposer._bounded_payload({'schema': 1, 'requirement': requirement,
            'references': [], 'previous_candidate': candidate, 'previous_validation': {'observations': verdict['observations']}}))
        if [f['path'] for f in candidate['files']] != [name]:
            raise ValueError('model returned files other than the selected source module')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('task', type=Path, help='directory with task.json, main.py probe and contract.json')
    parser.add_argument('--image', required=True, help='exact local Docker Python image ID')
    parser.add_argument('--rounds', type=int, choices=range(1, 9), default=2)
    parser.add_argument('--apply', action='store_true', help='atomically write back the verified module')
    args = parser.parse_args()
    runs = ROOT / 'bootstrap-runs'; runs.mkdir(exist_ok=True)
    output = Path(tempfile.mkdtemp(prefix='self-repair-', dir=runs))
    report = {'schema': 1, 'status': 'HOLD', 'applied': False, 'model_calls': 0, 'revisions': [],
              'model': os.environ.get('AUTOFORGE_MODEL'), 'run': str(output)}
    try:
        # Whole-module proposals on local CPU-offloaded models can take over a minute.
        proposer.HTTP_TIMEOUT = 210
        run(args.task, args.image, args.rounds, args.apply, output, report)
    except (OSError, ValueError, KeyError, builder.MissingPrerequisite, builder.BuildFailure) as exc:
        report['reason'] = str(exc)
    finally:
        checkpoint._atomic(output / 'report.json', checkpoint.canonical(report) + b'\n')
    print(json.dumps({k: v for k, v in report.items() if k != 'revisions'}, ensure_ascii=True))
    return 0 if report['status'] == 'PASS' else 2


if __name__ == '__main__':
    sys.exit(main())
