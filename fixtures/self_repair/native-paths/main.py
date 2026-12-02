"""JSONL probe; test inputs create files only inside the container's temporary directory."""
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
from unittest.mock import patch

import paths

for line in sys.stdin:
    binary, present, *platform = json.loads(line)
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        if binary == 'controller':
            folder, name, resolve = root / 'target/release', 'autoforge', paths.release_binary
        else:
            folder, name, resolve = root / 'runtime/julia-1.13.3/bin', 'julia', paths.julia_binary
        folder.mkdir(parents=True)
        for suffix in present:
            (folder / (name + suffix)).touch()
        if platform == ['windows-policy']:
            # Exercise the resolver's Windows branch without changing pathlib's host OS.
            with patch.object(paths, 'os', SimpleNamespace(name='nt'), create=True), patch.object(sys, 'platform', 'win32'):
                result = resolve(root)
        else:
            result = resolve(root)
        print(json.dumps(result.relative_to(root).as_posix()))
