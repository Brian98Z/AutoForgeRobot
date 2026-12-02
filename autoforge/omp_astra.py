"""No-tool patch proposals via the operator's own OMP configuration and credentials."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

MODEL = 'abmatrix/gpt-6.2-astra'


def completion(messages):
    exe = os.environ.get('AUTOFORGE_OMP') or shutil.which('omp')
    if not exe:
        raise ValueError('OMP unavailable: set AUTOFORGE_OMP to the installed executable')
    with tempfile.TemporaryDirectory(prefix='autoforge-astra-') as td:
        cmd = [str(Path(exe).resolve()), '--model', MODEL, '--no-session', '--no-tools', '--no-skills',
               '--no-context-files', '--no-rules', '--no-extensions', '--offline', '--no-title',
               '--thinking', 'low', '--mode', 'json', '--max-time', '180', '--system-prompt',
               messages[0]['content'], '-p']
        proc = subprocess.run(cmd, cwd=td, input=messages[1]['content'].encode(), capture_output=True, timeout=200)
    if proc.returncode:
        raise ValueError(f'OMP Astra exited {proc.returncode}; no fallback attempted')
    for line in reversed(proc.stdout.splitlines()):
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if not isinstance(event, dict) or event.get('type') != 'message_end':
            continue
        msg = event.get('message', {})
        if msg.get('role') != 'assistant':
            continue
        if (msg.get('provider'), msg.get('model'), msg.get('stopReason')) != ('abmatrix', 'gpt-6.2-astra', 'stop'):
            raise ValueError('OMP response incomplete or different model/provider; no fallback attempted')
        content = ''.join(b['text'] for b in msg['content'] if b['type'] == 'text')
        return {'model': msg['model'], 'provider': msg['provider'], 'id':msg.get('responseId'),
                'usage':msg.get('usage'), 'choices':[{'finish_reason':'stop','message':{'content':content}}]}
    raise ValueError('OMP returned no final assistant event')
