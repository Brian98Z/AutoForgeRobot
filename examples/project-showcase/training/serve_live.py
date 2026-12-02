"""Loopback-only casebook server. No downloads, training, ticket storage or replay fallback."""
import argparse
import gc
import hashlib
import json
import os
import threading
import time
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
os.environ['HF_HUB_OFFLINE'] = '1'
os.environ['TRANSFORMERS_OFFLINE'] = '1'


def verify(path, digest):
    with path.open('rb') as stream:
        if hashlib.file_digest(stream, 'sha256').hexdigest() != digest:
            raise ValueError(f'Checkpoint mismatch: {path.name}')


class Router:
    def __init__(self, base, adapter):
        self.base, self.adapter = base, adapter
        self.lock = threading.Lock()
        self.model = self.tokenizer = self.timer = None

    def load(self):
        import torch
        from transformers import AutoModelForCausalLM, AutoTokenizer
        from peft import PeftModel
        ids = json.loads((HERE / 'checkpoint.json').read_bytes())
        for name, digest in ids['base_files'].items():
            verify(self.base / name, digest)
        for name, digest in ids['adapter_files'].items():
            verify(self.adapter / name, digest)
        if not torch.cuda.is_available() or not torch.cuda.is_bf16_supported():
            raise RuntimeError('This demo requires a CUDA GPU with bfloat16 support.')
        tokenizer = AutoTokenizer.from_pretrained(str(self.base), local_files_only=True, trust_remote_code=False)
        if [tokenizer.encode(' '+s, add_special_tokens=False) for s in ('X','Y')] != [[1630],[816]]:
            raise ValueError('Label token IDs differ from the recorded model.')
        base = AutoModelForCausalLM.from_pretrained(str(self.base), local_files_only=True, trust_remote_code=False, use_safetensors=True, dtype=torch.bfloat16, device_map={'':'cuda'})
        self.model = PeftModel.from_pretrained(base,str(self.adapter),local_files_only=True,is_trainable=False).eval()
        self.tokenizer = tokenizer

    def release_if_idle(self):
        with self.lock:
            if self.model is not None and time.monotonic()-self.last_used >= 119:
                import torch
                self.model = self.tokenizer = None
                gc.collect(); torch.cuda.empty_cache()

    def compare(self, text):
        import torch
        if not self.lock.acquire(blocking=False):
            raise BlockingIOError('Another comparison is running. Please try again shortly.')
        try:
            if self.timer: self.timer.cancel()
            if self.model is None: self.load()
            ids = self.tokenizer('Ticket: '+text+'\nQueue:', return_tensors='pt').input_ids
            if ids.shape[1] > 256: raise ValueError('Ticket exceeds the 256-token prompt limit.')
            ids = ids.to('cuda')
            def predict():
                start=time.perf_counter()
                scores=self.model(input_ids=ids,use_cache=False).logits[0,-1,[1630,816]].float().cpu()
                probs=scores.softmax(0).tolist(); idx=int(scores.argmax())
                return {'label':('X','Y')[idx],'queue':('Billing','Delivery')[idx], 'billing_share':probs[0], 'delivery_share':probs[1], 'elapsed_ms':round(1000*(time.perf_counter()-start),1)}
            with torch.inference_mode():
                with self.model.disable_adapter(): before=predict()
                after=predict()
            return {'mode':'live','prompt_tokens':int(ids.shape[1]),'base':before,'adapter':after}
        finally:
            if self.model is not None:
                self.last_used=time.monotonic(); self.timer=threading.Timer(120,self.release_if_idle); self.timer.daemon=True; self.timer.start()
            self.lock.release()


class Handler(SimpleHTTPRequestHandler):
    def do_POST(self):
        def send(code, payload):
            data=json.dumps(payload).encode(); self.send_response(code); self.send_header('Content-Type','application/json'); self.send_header('Cache-Control','no-store'); self.send_header('Content-Length',str(len(data))); self.end_headers(); self.wfile.write(data)
        if self.path!='/api/compare': return send(404,{'error':'Unknown endpoint.'})
        host=f'127.0.0.1:{self.server.server_port}'
        if self.headers.get('Host')!=host or self.headers.get('Origin') not in (None,'http://'+host):return send(403,{'error':'Only same-origin local requests are accepted.'})
        if self.headers.get_content_type()!='application/json':return send(415,{'error':'JSON required.'})
        try:
            size=int(self.headers.get('Content-Length','0'))
            if not 1<=size<=8192: raise ValueError('Invalid request size.')
            data=json.loads(self.rfile.read(size)); text=data.get('ticket') if isinstance(data,dict) else None
            if not isinstance(text,str) or not text.strip() or len(text)>1024:raise ValueError('Enter 1–1,024 characters.')
            result=self.server.router.compare(text.strip())
        except ValueError as exc:return send(400,{'error':str(exc)})
        except BlockingIOError as exc:return send(429,{'error':str(exc)})
        except (RuntimeError,OSError,ImportError) as exc:
            print('Inference unavailable:',exc,flush=True);return send(503,{'error':'Local inference unavailable. Check weights, CUDA and Python dependencies in the server console.'})
        send(200,result)


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--base',type=Path);ap.add_argument('--adapter',type=Path);ap.add_argument('--port',type=int,default=18437);args=ap.parse_args()
    report=HERE.parents[2]/'bootstrap-runs/multiscene-code-v1/student/report.json'
    base=args.base or (Path(json.loads(report.read_bytes())['student_base']) if report.is_file() else None)
    adapter=args.adapter or report.parent/'candidate'
    if base is None or not base.is_dir() or not adapter.is_dir():ap.error('Supply --base and --adapter paths to the original local checkpoints.')
    server=ThreadingHTTPServer(('127.0.0.1',args.port),partial(Handler,directory=str(HERE.parent)));server.router=Router(base,adapter)
    print(f'Open http://127.0.0.1:{server.server_port}/training/index.html (Ctrl+C to stop)',flush=True);server.serve_forever()
