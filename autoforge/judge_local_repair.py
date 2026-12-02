"""Model-authored, line-addressed repairs to a checker body; never run the body here."""
import application_checkpoint as cp
import application_proposer as provider
import os
import ast
import re
import textwrap


def fault_span(source,hints):
    """Prefer the operation raising an exception, then a rejecting guard, then a success exit."""
    try:tree=ast.parse(source)
    except SyntaxError:return None
    parents={c:p for p in ast.walk(tree) for c in ast.iter_child_nodes(p)}
    for event in ('exception','return'):
        for hint in hints:
            m=re.search(r'checker '+event+r' at line (\d+)',hint)
            if not m:continue
            line=int(m[1]);nodes=[n for n in ast.walk(tree) if isinstance(n,ast.stmt) and n.lineno==line]
            if not nodes:continue
            node=min(nodes,key=lambda n:n.end_lineno-n.lineno)
            if isinstance(node,ast.Return) and isinstance(parents.get(node),ast.If):node=parents[node]
            if isinstance(parents.get(node),ast.For) and parents[node].end_lineno-parents[node].lineno<8:node=parents[node]
            if node.end_lineno-node.lineno<32:return node.lineno,node.end_lineno
    if any(h.startswith('false_accept:') for h in hints):
        for n in reversed(list(ast.walk(tree))):
            if isinstance(n,ast.Return) and isinstance(n.value,ast.Constant) and n.value.value is True:return n.lineno,n.end_lineno
    return None


def apply_patch(source, patch):
    lines=source.splitlines(keepends=True)
    start,end,text=patch['start'],patch['end'],patch['replacement']
    if type(start) is not int or type(end) is not int or not 1<=start<=end<=len(lines):
        raise ValueError('outside numbered source')
    if end-start+1>32 or (start==1 and end==len(lines)) or not isinstance(text,str) or len(text.splitlines())>48:
        raise ValueError('patch must edit one local block')
    revised=''.join(lines[:start-1])+text.rstrip('\n')+'\n'+''.join(lines[end:])
    if revised==source or len(revised.encode())>64000:raise ValueError('unchanged or oversized patch')
    try:compile(revised,'<checker>','exec')  # syntax only, never execute on host
    except (SyntaxError,ValueError) as exc:raise ValueError(f'invalid Python at line {getattr(exc,"lineno",None)}') from None
    return revised


def propose(source,brief,hints,previous,guide,record):
    props={'start':{'type':'integer'},'end':{'type':'integer'},'replacement':{'type':'string'}}
    schema={'type':'object','properties':props,'required':list(props),'additionalProperties':False}
    # Keep line addresses stable but omit the author's speculative comment-only lines.
    listing='\n'.join(f'{n}: {line}' for n,line in enumerate(source.splitlines(),1) if line.strip() and not line.lstrip().startswith('#'))
    span=fault_span(source,hints)
    if span:
        start,end=span;props.pop('start');props.pop('end');schema['required']=['replacement']
        record['target']=[start,end]
    prompt=('Repair ONE faulty block in the existing numbered Python checker. Return its inclusive original start and end line numbers and replacement Python lines with their indentation, WITHOUT line numbers. '
            'Prioritize the earliest failing operation in a trace. A return False line usually means its preceding if condition is wrong: repair the condition, do not just delete the return. '
            'If no failure line exists, add the missing check before success. Preserve unrelated tests; more edits can follow after execution. '
            'artifact is bytes already in memory, not a filename: decode text in memory. '+guide)
    payload={'public_requirement':brief['goal'],'observations':hints,'recent_attempts':previous[-3:],'numbered_checker':listing}
    if span:
        lines=source.splitlines();block='\n'.join(lines[start-1:end]);names=sorted({n.id for n in ast.walk(ast.parse(source)) if isinstance(n,ast.Name)})
        prompt='Return ONLY the Python replacement for the specified faulty block. Keep existing names. No comments. No unrelated checks.'
        payload={'block':block,'context_before':'\n'.join(lines[max(0,start-7):start-1])}
        if 'open(artifact' in block:
            payload['fix']='artifact contains ASCII file bytes, not a filename. Replace filesystem I/O with decoding the bytes and splitting into lines; keep the same result variable.'
        elif 'return True' in block and any(h.startswith('false_accept:') for h in hints):
            payload.update(fix='Before returning True, enforce the missing constraints below on the entire artifact using the parsed data. Preserve final return True.',violations=[h for h in hints if h.startswith('false_accept:')],names=names,requirement=brief['goal'])
        elif re.search(r'''(?:!=|==)\s*['"][-+.\d]+['"]''',block):
            payload['fix']='Compare these numeric attributes by their numeric values rather than literal strings. Keep the same required values and rejection. Change this guard only.'
        elif any(x in block for x in ('zip(','expected_faces','submitted_faces')):
            payload.update(fix='The ordering or reference connectivity is not unique. Replace this block with an order-independent geometric test; for triangles check actual directed edges and every outward normal relative to the interior, not a fixed connectivity list.',names=names,requirement=brief['goal'])
        else:payload.update(fix='Fix the reported discrepancy in this block only.',observations=hints,requirement=brief['goal'])
        if previous:payload['last_outcome']=previous[-1]['outcome']
    model=provider._endpoint()[2];body={'model':model,'messages':[{'role':'system','content':prompt},{'role':'user','content':cp.canonical(payload).decode()}],'temperature':0.1,'max_tokens':2048,'response_format':{'type':'json_schema','json_schema':{'name':'local_patch','strict':True,'schema':schema}}}
    if os.getenv('AUTOFORGE_ENABLE_THINKING')=='false':body['chat_template_kwargs']={'enable_thinking':False}
    record.update(model=model,request_sha256=cp.digest(cp.canonical(body)),diagnostics=hints)
    reply=provider.completion(body);choice=reply['choices'][0];record.update(response_id=reply.get('id'),finish_reason=choice.get('finish_reason'),usage=reply.get('usage'))
    if reply.get('model')!=model or choice['finish_reason']!='stop' or choice['message'].get('refusal'):raise ValueError('incomplete local patch')
    patch=provider._json_loads(choice['message']['content'],'local patch')
    if span:
        # The tool owns block placement, the model owns all replacement statements.
        indent=lines[start-1][:len(lines[start-1])-len(lines[start-1].lstrip())]
        patch={'start':start,'end':end,'replacement':textwrap.indent(textwrap.dedent(patch['replacement']).strip('\n'),indent)}
    record['patch']=patch
    return apply_patch(source,patch)
