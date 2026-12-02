"""Generate a behavior judge from a brief, challenge it in Docker, and optionally deliver with the exact qualified judge."""
import argparse
import base64
import json
import os
from pathlib import Path
import tempfile

import application_builder as builder
import application_checkpoint as cp
import application_proposer as provider
import creative_iteration
from artifact_generate import _bounded_bytes, _execute
from project_repair import apply_edits


# Model-authored Python is data on the controller. Never import it on the host.
TEXT={'type':'string'}
SCHEMA={'type':'object','additionalProperties':False,'required':['decision','reason','criteria','input_json','extension'], 'properties':{
    'decision':{'enum':['judge','review']},'reason':TEXT,'criteria':{'type':'array','items':TEXT,'maxItems':4},'input_json':{'type':'array','items':TEXT,'maxItems':4},'extension':TEXT}}


def load(path):
    cp.regular_chain(path)
    return cp._strict_decode(_bounded_bytes(path))


HARNESS="\n\nimport json, sys\nfrom pathlib import Path\ntry:\n    verdict = check(json.load(sys.stdin), Path('/candidate/artifact.bin').read_bytes()) is True\nexcept (ValueError, KeyError, TypeError, IndexError, UnicodeError):\n    verdict = False\nprint('PASS' if verdict else 'FAIL')\n"

def semantic_guidance(extension):
    contract = ('value is the already decoded JSON input; artifact is the output file itself, not a JSON envelope. '
                'Parse the raw file with Python stdlib. Enforce the brief without inventing required fields. ')
    if extension=='svg':
        return contract + ('Use xml.etree.ElementTree.fromstring(artifact) and expanded SVG namespace tags; never '
            'match serialized XML snippets. A viewBox does not require width or height attributes. Parse numeric '
            'lists with comma and/or whitespace separators. Compare polygon geometry independently of its starting '
            'vertex. Preserve paint order, check permitted attributes throughout, compare hex colors without case.')
    if extension=='obj':
        return contract + ('Resolve indices and check actual coordinates against the input dimensions. For an '
            'outward-oriented convex solid, test every triangle in submitted winding against a strictly interior '
            'point. Never flip a normal to make it pass. Each directed edge must have one opposite mate. Check '
            'signed volume, not a particular triangulation, vertex numbering or face order. Reject forbidden records.')
    return contract + 'Compare parsed properties, not serialization. Preserve every semantically significant ordering.'


def propose(brief, report):
    model=provider._endpoint()[2]
    messages=[{'role':'system','content':'Plan machine checks of the following requirement. Return 1-3 concise criteria and three short inputs. Each input_json string contains the serialized stdin value itself, never a goal, example wrapper or named variable unless stdin is explicitly an object. For unobservable preferences return decision review and a short reason.'},{'role':'user','content':brief['goal']}]
    messages[0]['content'] += ' decision=judge means objectively testable: choose judge for arithmetic or exact text transformations. decision=review means missing necessary external facts; do NOT use it merely because testing is needed.'
    semantic=report.get('representation')=='semantic'
    if semantic:messages[0]['content']+=' Plan for structural equivalence, not byte identity. A measurable geometry specification is objective even if many serializations are legal.'
    if report.get('external_evidence',{}).get('status')=='RECEIVED':
        messages.append({'role':'user','content':'Reconsider feasibility using this advisory data; do not invent requirements or change the original goal: '+cp.canonical(report['external_evidence']['information']).decode()})
    body={'model':model,'messages':messages,'temperature':0,'max_tokens':4096,'response_format':{'type':'json_schema','json_schema':{'name':'behavior_judge','strict':True,'schema':SCHEMA}}}
    example=brief['example'];scalar={str:'string',int:'number',float:'number',bool:'boolean'}
    typed=semantic and isinstance(example,dict) and bool(example) and all(type(v) in scalar for v in example.values())
    if typed:
        fields={k:{'type':scalar[type(v)]} for k,v in example.items()}
        item={'type':'object','properties':fields,'additionalProperties':False,'required':list(fields)}
        props=dict(SCHEMA['properties']);del props['input_json'];props['inputs']={'type':'array','items':item,'minItems':2,'maxItems':4}
        body['response_format']['json_schema']['schema']={'type':'object','properties':props,'required':list(props),'additionalProperties':False}
        messages[0]['content']+=' Instead of serialized input_json strings, use inputs: an array of two to four distinct parameter objects as defined in the response schema.'
    if report.get('artifact_format'):
        schema=body['response_format']['json_schema']['schema']
        body['response_format']['json_schema']['schema']={**schema,'properties':{**schema['properties'],'extension':{'enum':[report['artifact_format']]}}}
    if os.getenv('AUTOFORGE_ENABLE_THINKING')=='false':body['chat_template_kwargs']={'enable_thinking':False}
    report['judge_call']={'model':model,'request_sha256':cp.digest(cp.canonical(body))}
    envelope=provider.completion(body);choice=envelope['choices'][0]
    report['judge_call'].update(response_id=envelope.get('id'),usage=envelope.get('usage'))
    if envelope.get('model')!=model or choice['finish_reason']!='stop' or choice['message'].get('refusal'):raise ValueError('incomplete judge proposal or different provider model')
    plan=provider._json_loads(choice['message']['content'],'judge plan')
    if plan['decision']=='review':return plan
    if report.get('artifact_format') and plan['extension']!=report['artifact_format']:raise ValueError('planned extension differs from declared format')
    if typed:plan['input_json']=[cp.canonical(v).decode() for v in plan.pop('inputs')]
    schema={'type':'object','properties':{'python_code':TEXT},'additionalProperties':False,'required':['python_code']}
    body.update(messages=[{'role':'system','content':'You write Python functions. Return actual Python code in python_code, starting with def check(value, artifact): or a stdlib import. No URLs, prose or markdown.'},{'role':'user','content':'Implement check(value, artifact) returning True iff the bytes in artifact satisfy the following requirement for the decoded JSON input value. The function receives arguments; do NOT read stdin or print. Compare original bytes for exact-output requirements. Requirement: '+brief['goal']}],response_format={'type':'json_schema','json_schema':{'name':'validator','strict':True,'schema':schema}})
    if semantic:
        body['max_tokens']=6144
        body['messages'][0]['content']='Write a concise Python 3 stdlib validator, not an artifact generator. Return only imports and def check(value, artifact) in python_code. Use the actual file parser, no comments, no examples, no Markdown.'
        body['messages'][1]['content'] += ' '+semantic_guidance(plan['extension'])
    envelope=provider.completion(body);choice=envelope['choices'][0];report['validator_call']={'model':envelope.get('model'),'response_id':envelope.get('id'),'usage':envelope.get('usage'),'finish_reason':choice.get('finish_reason'),'request_sha256':cp.digest(cp.canonical(body))}
    if envelope.get('model')!=model or choice['finish_reason']!='stop':raise ValueError('incomplete validator source')
    source=provider._json_loads(choice['message']['content'],'judge source')['python_code']
    return {**plan,'validator':source+HARNESS}


def blind_controls(brief, report):
    """Generate contrast pairs without showing the validator or its proposed cases."""
    model=provider._endpoint()[2]
    item={'type':'object','properties':{'input_json':TEXT,'good_text':TEXT,'bad_text':TEXT},'required':['input_json','good_text','bad_text'],'additionalProperties':False}
    schema={'type':'object','properties':{'pairs':{'type':'array','items':item}},'required':['pairs'],'additionalProperties':False}
    prompt='Invent three distinct actual stdin values of the type described in the requirement. input_json is the serialized value fed to the program, NOT a task or goal envelope. For each give the exact UTF-8 output (including specified final LF) and a well-formed semantically wrong output for that same input. Return empty pairs for subjective or binary outputs.'
    body={'model':model,'temperature':0,'max_tokens':2048,'messages':[{'role':'system','content':prompt},{'role':'user','content':brief['goal']}], 'response_format':{'type':'json_schema','json_schema':{'name':'challenge','strict':True,'schema':schema}}}
    if os.getenv('AUTOFORGE_ENABLE_THINKING')=='false':body['chat_template_kwargs']={'enable_thinking':False}
    reply=provider.completion(body);choice=reply['choices'][0];report['challenge_call']={'model':reply.get('model'),'response_id':reply.get('id'),'usage':reply.get('usage')}
    if reply.get('model')!=model or choice['finish_reason']!='stop':raise ValueError('incomplete blind controls')
    items=provider._json_loads(choice['message']['content'],'blind controls')['pairs'];rows=[]
    for row in items:
        inp=provider._json_loads(row['input_json'],'control input')
        for field,wanted in [('good_text',True),('bad_text',False)]:
            rows.append({'input':inp,'artifact_b64':base64.b64encode(row[field].encode()).decode(),'accept':wanted})
    return {'brief_sha256':cp.digest(cp.canonical(brief)),'controls':rows}


def controls(suite, brief_hash):
    if suite.get('brief_sha256')!=brief_hash:raise ValueError('controls belong to a different brief')
    rows=suite['controls']
    if not isinstance(rows,list) or not 4<=len(rows)<=64:raise ValueError('need 4..64 externally labeled controls')
    seen=set();groups={};clean=[]
    for r in rows:
        if type(r.get('accept')) is not bool or set(r)!={'input','artifact_b64','accept'}:raise ValueError('invalid control')
        data=base64.b64decode(r['artifact_b64'],validate=True);inp=cp.canonical(r['input']);key=(cp.digest(inp),cp.digest(data))
        if key in seen or max(len(data),len(inp))>65536:raise ValueError('duplicate or oversized control')
        seen.add(key);groups.setdefault(key[0],set()).add(r['accept']);clean.append((inp,data,r['accept']))
    if suite.get('representation')=='semantic':
        good_counts={inp:0 for inp,_,_ in clean}
        for inp,_,ok in clean:good_counts[inp]+=int(ok)
        if len(good_counts)<4 or min(good_counts.values())<2:raise ValueError('semantic calibration needs four input groups, each with at least two distinct valid encodings')
    if len(groups)<2 or any(k!={True,False} for k in groups.values()):raise ValueError('need contrasting good and bad artifacts for each of at least two distinct inputs')
    return clean


def challenge(code, pairs, image):
    counts={'true_accept':0,'true_reject':0,'false_accept':0,'false_reject':0,'invalid_verdict':0};rows=[]
    for inp,artifact,wanted in pairs:
        stdout,_,rc,limited=_execute(code,inp,image,8,artifact=artifact)
        token=stdout.strip();actual=None if limited or rc or token not in (b'PASS',b'FAIL') else token==b'PASS'
        category='invalid_verdict' if actual is None else ('true_accept' if wanted else 'false_accept') if actual else ('false_reject' if wanted else 'true_reject')
        counts[category]+=1;rows.append({'input_sha256':cp.digest(inp),'artifact_sha256':cp.digest(artifact),'expected':wanted,'actual':actual,'category':category})
    passed=counts['true_accept']>=2 and counts['true_reject']>=2 and not any(counts[k] for k in ('false_accept','false_reject','invalid_verdict'))
    return {'qualified':passed,'counts':counts,'rows':rows}


def contrast_feedback(dev, verdicts):
    """Use only development observations; return fixed diagnostic categories, never payloads."""
    good={}
    for inp,data,wanted in dev:
        if wanted:good.setdefault(inp,[]).append(data)
    findings=set()
    for (inp,bad,wanted),row in zip(dev,verdicts):
        if wanted or row['category']!='false_accept':continue
        for valid in good[inp]:
            if bad==valid.rstrip(b'\r\n') and valid!=bad:
                findings.add('A negative missing a required final line ending was accepted. Check the final record as well as separators and the empty-output rule.')
            elif bad.rstrip(b'\r\n')==valid.rstrip(b'\r\n'):
                findings.add('An incorrect trailing line ending was accepted; enforce byte framing exactly as specified.')
            else:
                findings.add('A well-formed or malformed but incorrect output was accepted. Compare the complete expected result against the original artifact.')
    return sorted(findings)


# Operator annotations are diagnostic only. Never interpolate free text from an index.
_CLASSES={
    'canonical':'valid standard encoding', 'equivalent':'valid alternative encoding of the same geometry',
    'wrong-radius':'incorrect circle radius', 'wrong-fill':'incorrect paint color', 'wrong-vertex':'incorrect polygon vertex',
    'forbidden-transform':'forbidden SVG transform', 'wrong-layering':'incorrect paint order',
    'wrong-dimensions':'incorrect solid dimensions', 'reversed-face':'inward triangle winding',
    'duplicate-face':'duplicated triangle', 'open-shell':'open shell', 'degenerate-face':'degenerate triangle',
}


def semantic_feedback(dev, rows, index, code, image):
    """Summarize failed development classes; locate representative false returns inside Docker."""
    from collections import Counter
    counts=Counter(); representatives={}
    for pair,row in zip(dev,rows,strict=True):
        category=row['category']
        if category not in ('false_reject','false_accept','invalid_verdict'):continue
        kind=_CLASSES.get(index.get(row['artifact_sha256']), 'unclassified')
        counts[category,kind]+=1
        if category=='false_reject':representatives.setdefault(kind,pair)
    hints=[f'{category}: {kind} ({n} development cases).' for (category,kind),n in sorted(counts.items())]
    # Replay is never a vote. Only bounded line numbers from the candidate's own check cross back.
    tracer=b'''import sys
def _observe(frame,event,arg):
    if frame.f_code.co_filename == '<checker>' and frame.f_code.co_name == 'check':
        if event == 'return' and arg is False: print('RETURN',frame.f_lineno,file=sys.stderr)
        if event == 'exception': print('EXCEPTION',frame.f_lineno,file=sys.stderr)
    return _observe
sys.settrace(_observe)
'''
    replay=tracer+b'exec(compile('+repr(code).encode()+b", '<checker>', 'exec'))\n"
    import re
    for kind,(inp,data,_) in list(representatives.items())[:2]:
        stdout,err,rc,limited=_execute(replay,inp,image,8,artifact=data)
        if limited or rc or stdout.strip()!=b'FAIL':continue
        marks=re.findall(rb'^(RETURN|EXCEPTION) ([1-9][0-9]{0,4})\r?$',err,re.M)
        for event,num in marks[-2:]:
            if int(num)<=len(code.splitlines()):hints.append(f'{kind}: checker {event.decode().lower()} at line {int(num)} (diagnostic replay).')
    return hints


def qualify_revision(brief, code, pairs, image, out, report, *, diagnostic_index=None):
    """Bounded repair on development errors; private controls are queried at most once."""
    groups={}
    for inp,data,wanted in pairs:
        groups.setdefault(inp,set()).add(wanted)
    ordered=sorted(groups,key=cp.digest)
    if len(ordered)<4 or any(labels!={True,False} for labels in groups.values()):
        report['repair_policy']='one-shot: insufficient disjoint contrasting inputs for repair'
        report['calibration']=challenge(code,pairs,image)
        return code
    private=set(ordered[1::2]);dev=[p for p in pairs if p[0] not in private];hold=[p for p in pairs if p[0] in private]
    semantic=report.get('representation')=='semantic'
    budget=report.get('local_repairs',8) if semantic else 1
    if type(budget) is not int or not 1<=budget<=16:raise ValueError('judge repair budget must be 1..16')
    stalled=0
    split={'development_inputs':[cp.digest(x) for x in ordered if x not in private],
           'holdout_inputs':[cp.digest(x) for x in ordered if x in private], 'repair_budget':budget}
    cp._atomic(out/'split.json',cp.canonical(split));report['split_sha256']=cp.digest(cp.canonical(split))
    history=report['development']=[]
    test=challenge(code,dev,image);history.append({'validator_sha256':cp.digest(code),**test})
    attempts=report['local_attempts']=[];recent=[];seen={cp.digest(code)}
    for turn in range(budget+1):
        if test['qualified']:
            # Freeze the exact revision before running private controls. No retry after this point.
            cp._atomic(out/'final-validator.py',code)
            final=challenge(code,hold,image);report['holdout']=final
            report['repair_stop']='qualified' if final['qualified'] else 'holdout_failed'
            report['calibration']={'qualified':final['qualified'],'counts':{k:n+final['counts'][k] for k,n in test['counts'].items()},'rows':test['rows']+final['rows']}
            return code
        if turn==budget:
            report['repair_stop']='budget_exhausted';break
        if semantic:
            import judge_local_repair as local
            hints=semantic_feedback(dev,test['rows'],diagnostic_index or {},code,image)
            record={'turn':turn+1,'parent_sha256':cp.digest(code)};attempts.append(record)
            score_before=test['counts']['true_accept']+test['counts']['true_reject']
            try:
                source=local.propose(code.decode().removesuffix(HARNESS),brief,hints,recent,semantic_guidance(report['extension']),record)
                candidate=(source+HARNESS).encode();key=cp.digest(candidate)
                if key in seen:raise ValueError('duplicate patch result')
                seen.add(key);record['candidate_sha256']=key;cp._atomic(out/f'candidate-{turn+1}.py',candidate)
                trial=challenge(candidate,dev,image);history.append({'validator_sha256':key,**trial});record['counts']=trial['counts']
                correct={'true_accept','true_reject'}
                regressed=any(before['category'] in correct and after['category'] not in correct for before,after in zip(test['rows'],trial['rows']))
                improved=sum(trial['counts'][k] for k in correct)>sum(test['counts'][k] for k in correct)
                # A repaired early parser can uncover a second, independent rejection with identical counts.
                moved=not improved and not regressed and record.get('target') and semantic_feedback(dev,trial['rows'],diagnostic_index or {},candidate,image)!=hints
                record['outcome']='rolled back: regressed' if regressed else 'retained' if improved or moved else 'rolled back: no progress'
                if record['outcome']=='retained':code,test=candidate,trial
            except (ValueError,KeyError,TypeError) as exc:record['outcome']='rejected: '+str(exc)[:160]
            recent.append({k:record[k] for k in ('patch','outcome','counts') if k in record})
            score_after=test['counts']['true_accept']+test['counts']['true_reject']
            stalled=0 if score_after>score_before else stalled+1
            record['cycles_without_score_gain']=stalled
            cp._atomic(out/'repair-trace.json',cp.canonical(attempts));print('LOCAL',out.name,turn+1,record['outcome'],test['counts'],flush=True)
            if stalled>=3:
                report['repair_stop']='no_progress';break
            continue
        model=provider._endpoint()[2];schema={'type':'object','properties':{'old':TEXT,'new':TEXT},'required':['old','new'],'additionalProperties':False}
        hints=contrast_feedback(dev,test['rows'])
        report['repair_diagnostics']=hints
        payload={'requirement':brief,'check_source':code.decode().removesuffix(HARNESS),'development_counts':test['counts'],'development_diagnostics':hints}
        body={'model':model,'messages':[{'role':'system','content':'Make one minimal Python source edit that fixes the diagnosed discrepancy. Return old (unique exact source substring) and new (replacement substring). Preserve unrelated behavior. Pay attention to literal bytes, not just parsed values. Do not replace the harness, print verdicts or weaken the requirement.'},{'role':'user','content':cp.canonical(payload).decode()}], 'temperature':0,'max_tokens':2048,'response_format':{'type':'json_schema','json_schema':{'name':'judge_edit','strict':True,'schema':schema}}}
        if os.getenv('AUTOFORGE_ENABLE_THINKING')=='false':body['chat_template_kwargs']={'enable_thinking':False}
        call=report['repair_call']={'model':model,'request_sha256':cp.digest(cp.canonical(body))}
        reply=provider.completion(body);choice=reply['choices'][0];call.update(response_id=reply.get('id'),usage=reply.get('usage'))
        if reply.get('model')!=model or choice.get('finish_reason')!='stop' or choice['message'].get('refusal'):raise ValueError('incomplete repair proposal')
        patch=provider._json_loads(choice['message']['content'],'judge edit')
        if not isinstance(patch,dict) or set(patch)!={'old','new'}:raise ValueError('invalid judge edit')
        revised=apply_edits({'judge.py':payload['check_source'].encode()},[{**patch,'path':'judge.py'}])['judge.py']+HARNESS.encode()
        if len(revised)>65536:raise ValueError('oversized judge revision')
        if revised==code:break
        code=revised;cp._atomic(out/'revised-validator.py',code)
        test=challenge(code,dev,image);history.append({'validator_sha256':cp.digest(code),**test})
    report['calibration']=test;return code


def reference_controls(reference, inputs, image):
    """For canonical byte formats only: use an independently trusted executable spec, never model votes."""
    groups=[]
    for value in inputs:
        inp=cp.canonical(value)
        good,_,rc,limited=_execute(reference,inp,image,8)
        if rc or limited or len(good)>65536: raise ValueError('reference failed or exceeded calibration limits')
        groups.append((inp,good))
    distinct={good for _,good in groups}
    if len(distinct)<2: raise ValueError('reference needs contrasting outputs to challenge input sensitivity')
    pairs=[]
    for inp,good in groups:
        pairs.append((inp,good,True))
        # Wrong result from another input is well-formed; catches format-only judges.
        swapped=next(b for _,b in groups if b!=good)
        changed=good[:-1]+bytes([good[-1]^1]) if good else b'x'
        for bad in dict.fromkeys((swapped,changed)): pairs.append((inp,bad,False))
    return pairs


def request_evidence(brief, reason, report):
    """One advisory call, no holdout samples, no authority to change the gate."""
    model=provider._endpoint()[2]
    fields=('missing_information','suggested_check','observable_signal')
    schema={'type':'object','properties':{k:TEXT for k in fields},'required':list(fields),'additionalProperties':False}
    context={'brief':brief,'review_reason':reason,'observed_counts':report.get('calibration',report.get('blind_challenge',{})).get('counts',{})}
    body={'model':model,'messages':[{'role':'system','content':'This workflow is unattended. Identify a missing fact, one reproducible machine check, and the signal that would support or refute the claim. Never ask a person, invent evidence, issue approvals, or change policy.'},{'role':'user','content':cp.canonical(context).decode()}],'temperature':0,'max_tokens':768,'response_format':{'type':'json_schema','json_schema':{'name':'evidence_request','strict':True,'schema':schema}}}
    if os.getenv('AUTOFORGE_ENABLE_THINKING')=='false':body['chat_template_kwargs']={'enable_thinking':False}
    entry=report['external_evidence']={'kind':'advice_only','model':model,'request_sha256':cp.digest(cp.canonical(body)),'status':'UNAVAILABLE'}
    try:
        reply=provider.completion(body);choice=reply['choices'][0];entry.update(response_id=reply.get('id'),usage=reply.get('usage'))
        if reply.get('model')!=model or choice['finish_reason']!='stop':raise ValueError('incomplete advisor response')
        advice=provider._json_loads(choice['message']['content'],'advice')
        if not isinstance(advice,dict) or set(advice)!=set(fields) or any(not isinstance(x,str) or len(x)>2048 for x in advice.values()):raise ValueError('invalid advisory fields')
        entry.update(status='RECEIVED',information=advice)
    except (ValueError,OSError,KeyError,TypeError,IndexError) as exc:entry['reason']=str(exc)


def corroborate(brief, pairs, inputs, image, out, report):
    """Test blind labels against a separately prompted executable witness; correlated errors remain possible."""
    model=provider._endpoint()[2]
    schema={'type':'object','properties':{'mode':{'enum':['exact','unsupported']},'source':TEXT},'required':['mode','source'],'additionalProperties':False}
    body={'model':model,'temperature':0,'max_tokens':2048,'messages':[{'role':'system','content':'For a uniquely byte-determined output specification, implement an independent concise Python stdlib reference: read JSON stdin, emit the correct bytes on stdout. Return mode exact with source. For subjective or non-unique output return unsupported and empty source.'},{'role':'user','content':cp.canonical(brief).decode()}],'response_format':{'type':'json_schema','json_schema':{'name':'witness','strict':True,'schema':schema}}}
    if os.getenv('AUTOFORGE_ENABLE_THINKING')=='false':body['chat_template_kwargs']={'enable_thinking':False}
    reply=provider.completion(body);choice=reply['choices'][0];report['witness_call']={'model':reply.get('model'),'response_id':reply.get('id'),'usage':reply.get('usage')}
    if reply.get('model')!=model or choice['finish_reason']!='stop':raise ValueError('incomplete witness response')
    response=provider._json_loads(choice['message']['content'],'witness');code=response['source'].encode()
    if response.get('mode')!='exact' or not 1<=len(code)<=65536:raise ValueError('no unique executable witness')
    (out/'witness.py').write_bytes(code);report['witness_sha256']=cp.digest(code);outputs={}
    for inp,artifact,wanted in pairs:
        if inp not in outputs:
            actual,_,rc,limited=_execute(code,inp,image,8)
            if rc or limited:raise ValueError('witness failed on blind input')
            outputs[inp]=actual
        if (outputs[inp]==artifact)!=wanted:raise ValueError('executed witness contradicts blind label')
    if not set(outputs)-{cp.canonical(v) for v in inputs}:raise ValueError('no fresh blind input')
    return pairs+reference_controls(code,inputs,image)


def run(a,report):
    import re
    if a.goal is not None:
        brief={'goal':a.goal,'example':None}
    else:
        brief=load(a.brief)
    if not isinstance(brief,dict) or set(brief)!={'goal','example'} or not isinstance(brief['goal'],str) or not brief['goal'].strip():raise ValueError('expected public goal and example')
    key=cp.digest(cp.canonical(brief));suite=load(a.controls) if a.controls else None
    if suite is not None:
        report['representation']=suite.get('representation','unspecified')
        if report['representation'] not in ('unspecified','semantic'):raise ValueError('unknown control representation')
    report['evidence_source']='supplied_controls' if a.controls else 'trusted_reference' if a.exact_reference else 'blind_model_challenge'
    pairs=controls(suite,key) if suite is not None else []
    ref=None
    if a.exact_reference:
        cp.regular_chain(a.exact_reference);ref=_bounded_bytes(a.exact_reference)
    image=a.image;builder.preflight('docker',image)
    registration={'schema':1,'brief_sha256':key,'controls_sha256':cp.digest(cp.canonical(suite)) if pairs else None,'image':image,'gate':'all paired labels must match, both classes required; crash or timeout is not rejection'}
    index=None
    if getattr(a,'diagnostic_index',None):
        if report.get('representation')!='semantic':raise ValueError('diagnostic index requires semantic controls')
        index=load(a.diagnostic_index)
        if not isinstance(index,dict) or set(index)!={cp.digest(data) for _,data,_ in pairs} or any(not isinstance(k,str) or k not in _CLASSES for k in index.values()):raise ValueError('invalid diagnostic class index')
        if any((index[cp.digest(data)] in ('canonical','equivalent'))!=ok for _,data,ok in pairs):raise ValueError('diagnostic class conflicts with label')
        registration['diagnostic_index_sha256']=cp.digest(cp.canonical(index))
    registration['exact_reference_sha256']=cp.digest(ref) if ref is not None else None
    registration['repair_policy']='SHA256 order, odd positions reserved; development-only edits; one terminal holdout query; otherwise one-shot'
    registration['repair_budget']=report.get('local_repairs',8) if report.get('representation')=='semantic' else 1
    cp._atomic(a.output/'registration.json',cp.canonical(registration));proposal=propose(brief,report)
    cp._atomic(a.output/'proposal.json',cp.canonical(proposal))
    if proposal['decision']=='review':
        request_evidence(brief,proposal['reason'],report)
        if report['external_evidence']['status']!='RECEIVED':report.update(status='HOLD',reason=proposal['reason']);return
        report['first_judge_call']=report['judge_call'];proposal=propose(brief,report)
        cp._atomic(a.output/'replanned-proposal.json',cp.canonical(proposal))
        if proposal['decision']=='review':report.update(status='HOLD',reason=proposal['reason']);return
    if proposal['decision']!='judge':raise ValueError('invalid decision')
    code=proposal['validator'].encode();criteria=proposal['criteria'];raw=proposal['input_json'];ext=proposal['extension']
    if not 1<=len(code)<=65536 or not re.fullmatch('[a-z0-9]{1,12}',ext):raise ValueError('invalid judge or extension')
    if not isinstance(criteria,list) or not 1<=len(criteria)<=16 or any(not isinstance(v,str) or not 0<len(v.strip())<=512 for v in criteria):raise ValueError('invalid criteria')
    if not isinstance(raw,list) or not 1<=len(raw)<=16:raise ValueError('expected varied case inputs')
    inputs=[provider._json_loads(x,'case input') for x in raw];unique={cp.digest(cp.canonical(v)) for v in inputs}
    if len(unique)!=len(inputs):raise ValueError('duplicate proposed inputs')
    if len(inputs)==1 and brief['example'] is not None and cp.digest(cp.canonical(brief['example'])) not in unique:
        inputs.append(brief['example']);report['additional_public_example']=True
    if len(inputs)<2:raise ValueError('need at least two distinct replay inputs')
    cases=[{'name':f'sample-{i}.{ext}','criterion':'Conform to the frozen behavioral specification','input':v} for i,v in enumerate(inputs)]
    report.update(validator_sha256=cp.digest(code),criteria=criteria,extension=ext,generated_cases=len(raw),replay_cases=len(cases))
    if ref is not None: pairs=reference_controls(ref,inputs,image)
    if not pairs:
        try:
            blind=blind_controls(brief,report);cp._atomic(a.output/'blind-controls.json',cp.canonical(blind))
            pairs=corroborate(brief,controls(blind,key),inputs,image,a.output,report)
            report['evidence_source']='model-assisted: blind contrasts plus sandboxed exact-output witness; correlated errors possible'
        except (ValueError,OSError,KeyError,TypeError,IndexError) as exc:
            report.update(status='HOLD',reason=str(exc));request_evidence(brief,report['reason'],report);return
    code=qualify_revision(brief,code,pairs,image,a.output,report,diagnostic_index=index)
    report['validator_sha256']=cp.digest(code);calibration=report['calibration']
    if not calibration['qualified']:
        report.update(status='HOLD',reason='judge failed calibration; no qualification or delivery')
        if report.get('repair_stop') not in ('budget_exhausted','no_progress','holdout_failed'):request_evidence(brief,report['reason'],report)
        return
    task=a.output/'qualified-task'
    with tempfile.TemporaryDirectory(dir=a.output) as td:
        staging=Path(td)/'task';staging.mkdir()
        for k,b in [('brief.json',cp.canonical(brief)),('cases.json',cp.canonical(cases)),('validate.py',code)]: (staging/k).write_bytes(b)
        receipt={**registration,'evidence_source':report['evidence_source'],'validator_sha256':cp.digest(code),'cases_sha256':cp.digest(cp.canonical(cases)),'calibration_sha256':cp.digest(cp.canonical(calibration))}
        if 'split_sha256' in report:receipt['split_sha256']=report['split_sha256']
        (staging/'qualification.json').write_bytes(cp.canonical(receipt));staging.rename(task)
    report['status']='QUALIFIED'
    if a.deliver:
        out=a.output/'delivery';out.mkdir();r={'status':'HOLD','model_calls':0,'attempts':[]}
        # The downstream loop consumes exactly the judge bytes challenged above.
        creative_iteration.run(task,out,image,a.rounds,r,qualification=receipt)
        cp._atomic(out/'report.json',cp.canonical(r));report['status']=r['status'];report['delivery_calls']=r['model_calls']


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('brief',type=Path,nargs='?');p.add_argument('output',type=Path);p.add_argument('--goal',help='plain-language requirement instead of brief JSON')
    group=p.add_mutually_exclusive_group();group.add_argument('--controls',type=Path);group.add_argument('--exact-reference',type=Path,help='independently trusted Python generator; use ONLY when each input has exactly one valid byte output')
    p.add_argument('--artifact-format',choices=('svg','obj'),help='bind a known output format from the public requirement before planning')
    p.add_argument('--diagnostic-index',type=Path,help='optional frozen artifact-digest to mutation-class index for semantic development feedback only')
    p.add_argument('--local-repairs',type=int,choices=range(1,17),default=8,help='maximum local semantic judge edits on development controls')
    p.add_argument('--image',required=True);p.add_argument('--allow-model',required=True,action='store_true');p.add_argument('--deliver',action='store_true');p.add_argument('--rounds',choices=range(1,6),type=int,default=3);a=p.parse_intermixed_args(argv)
    if (a.brief is None)==(a.goal is None):p.error('supply one brief file or --goal, not both')
    cp.regular_chain(a.output);a.output.mkdir(parents=True,exist_ok=False);report={'schema':1,'status':'HOLD'}
    report['local_repairs']=a.local_repairs
    if a.artifact_format:report['artifact_format']=a.artifact_format
    try:run(a,report)
    except (ValueError,OSError,KeyError,TypeError,AttributeError,IndexError,builder.BuildFailure,builder.MissingPrerequisite) as exc:report.update(status='HOLD',reason=str(exc))
    cp._atomic(a.output/'report.json',cp.canonical(report));print(json.dumps({k:v for k,v in report.items() if k not in ('calibration','criteria')}));return 0 if report['status'] in ('DELIVERED','QUALIFIED') else 2

if __name__=='__main__':raise SystemExit(main())
