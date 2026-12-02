"""Run a Python generator with one JSON input; publish stdout verbatim as one artifact."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

import application_builder as builder
from application_checkpoint import regular_chain


def _bounded_bytes(path):
    with path.open('rb') as stream:
        data = stream.read(builder.MAX_INPUT + 1)
    if len(data) > builder.MAX_INPUT:
        raise ValueError('source, input or validator exceeds byte limit')
    return data


def _execute(code, payload, image, timeout, *, artifact=None):
    with tempfile.TemporaryDirectory(prefix='autoforge-artifact-') as temp:
        stage = Path(temp).resolve()
        entry = stage / 'main.py'; entry.write_bytes(code); entry.chmod(0o644); stage.chmod(0o755)
        if artifact is not None:
            proposed = stage / 'artifact.bin'; proposed.write_bytes(artifact); proposed.chmod(0o644)
        return builder._container('docker', image, stage, payload, timeout)

class ValidationRejected(ValueError):
    def __init__(self, rc, limited):
        self.diagnostic_code = None if limited else rc
        super().__init__(f'validator did not accept artifact (exit={rc}, time/output limit={limited}); no artifact published')



def generate(source, input_file, output, image, timeout, expected, validator=None):
    regular_chain(output)
    if output.exists() or not output.parent.is_dir():
        raise ValueError('output must be a new file in an existing directory')
    if expected is not None and not re.fullmatch('[0-9a-f]{64}', expected):
        raise ValueError('expected SHA-256 must be 64 lowercase hex digits')
    code, payload = _bounded_bytes(source), _bounded_bytes(input_file)
    checker = None if validator is None else _bounded_bytes(validator)
    builder._strict_loads(payload)
    builder.preflight('docker', image)
    data, _, rc, limited = _execute(code, payload, image, timeout)
    if limited or rc:
        raise ValueError(f'generator did not complete (exit={rc}, time/output limit={limited}); no artifact published')
    digest = hashlib.sha256(data).hexdigest()
    if expected is not None and expected != digest:
        raise ValueError('artifact SHA-256 mismatch; no artifact published')
    if checker is not None:
        verdict, _, rc, limited = _execute(checker, payload, image, timeout, artifact=data)
        if limited or rc or verdict.strip() != b'PASS':
            raise ValidationRejected(rc, limited)
    # Same-filesystem link installs complete bytes without clobbering a racing writer.
    fd, name = tempfile.mkstemp(dir=output.parent)
    pending = Path(name)
    try:
        with os.fdopen(fd, 'wb') as stream:
            stream.write(data); stream.flush(); os.fsync(stream.fileno())
        os.link(pending, output)
    finally:
        pending.unlink(missing_ok=True)
    return {'status':'GENERATED', 'path':str(output), 'bytes':len(data), 'sha256':digest,
            'expected_digest_checked':expected is not None, 'image':image,
            'validation':{'status':'NOT_RUN' if checker is None else 'PASS',
                          'validator_sha256':hashlib.sha256(checker).hexdigest() if checker is not None else None},
            'source_sha256':hashlib.sha256(code).hexdigest(), 'input_sha256':hashlib.sha256(payload).hexdigest()}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('source', type=Path); p.add_argument('input_file', type=Path); p.add_argument('output', type=Path)
    p.add_argument('--image', required=True, help='exact local Linux Docker image ID containing Python')
    p.add_argument('--timeout', type=int, choices=range(1,61), default=10, metavar='1..60')
    p.add_argument('--expect-sha256', help='optional independent byte identity required before publication')
    p.add_argument('--validator', type=Path, help='trusted Python validator; reads artifact.bin and JSON stdin; must print PASS')
    args = p.parse_args()
    try:
        result = generate(args.source,args.input_file,args.output,args.image,args.timeout,args.expect_sha256,args.validator)
    except (OSError, ValueError, builder.BuildFailure, builder.MissingPrerequisite, subprocess.SubprocessError) as exc:
        print(json.dumps({'status':'ERROR', 'reason':str(exc)}), file=sys.stderr); return 2
    print(json.dumps(result)); return 0


if __name__ == '__main__':
    raise SystemExit(main())
