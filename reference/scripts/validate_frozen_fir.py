"""Evaluate an existing FIR across sessions; no coefficient or held-out alignment fit."""
from fit_session_fir import ROOT,np,PERIOD,PREFIX,predict,gate_check
from route_probe import sha,write_json
from analyze_route import read_wav,lag
from investigate_repeatability import norm_error,fraction_fit
import argparse,json

def load(label):
    path=ROOT/'captures'/f'{label}_physical.wav'
    m=json.loads(path.with_suffix('.json').read_text())
    sp=ROOT/'probes'/m['source_file']
    assert sha(path)==m['sha256'] and sha(sp)==m['source_sha256']
    x=read_wav(sp);data=read_wav(path)
    # Recorder start differs across runs. Only the initial qualification probe
    # determines integer alignment; never use held-out content to optimize it.
    offset=lag(data[:PERIOD+48000,0],x[:PERIOD,0])-PREFIX
    y=data[offset:] if offset>=0 else np.pad(data,((-offset,0),(0,0)))
    return m,x,y,offset

def main():
    p=argparse.ArgumentParser();p.add_argument('labels',nargs='+');a=p.parse_args()
    reference='thx_fir03';r=json.loads((ROOT/f'{reference}-fir-report.json').read_text())
    model=ROOT/r['model']['file'];digest=sha(model)
    assert digest==r['model']['sha256']
    z=np.load(model);h=z['fir'];assert int(z['prefix_frames'])==PREFIX and int(z['sample_rate'])==48000
    bm,bx,by,bo=load(reference)
    bs=next(s for s in bm['segments'] if s['name']=='pre_gate')
    start=bm['schedule_start_output_frame']+bs['start']+PERIOD
    baseline=by[start:start+PERIOD]
    results=[];gate_waves={}
    for label in a.labels:
        m,x,y,offset=load(label);origin=m['schedule_start_output_frame']
        checks=gate_check(y,m['segments'],origin)
        qualified=all(c['accepted'] for c in checks) and not m['flags'] and m['endpoints_before']==m['endpoints_after'] and m['peak']<.05
        s=next(s for s in m['segments'] if s['name']=='pre_gate');start=origin+s['start']+PERIOD
        gate_waves[label]=y[start:start+PERIOD]
        diagnostic,_=fraction_fit(gate_waves[label],baseline)
        row={'label':label,'capture_sha256':m['sha256'],'source_sha256':m['source_sha256'],
             'recorder_alignment_frames':offset,'gate_checks':checks,'qualified':qualified,
             'gate_vs_fir03_diagnostic':diagnostic,'peak':m['peak'],'flags':m['flags'],
             'endpoints_unchanged':m['endpoints_before']==m['endpoints_after'],'heldout':[]}
        for s in m['segments']:
            if not s['name'].startswith('heldout'):continue
            start=origin+s['start'];frames=s['frames'];actual=y[start:start+frames]
            assert len(actual)==frames
            prediction=predict(x,h,start,frames)
            row['heldout'].append({'name':s['name'],'relative_error':norm_error(prediction,actual),
                'per_ear_relative_error':[norm_error(prediction[:,i],actual[:,i]) for i in range(2)],
                'maximum_absolute_error':float(abs(prediction-actual).max())})
        results.append(row)
    assert sha(model)==digest
    pairs=[{'session':later,'reference':earlier,'relative_error':norm_error(gate_waves[later],gate_waves[earlier])}
           for i,later in enumerate(a.labels) for earlier in a.labels[:i]]
    report={'model':r['model'],'sessions':results,'pairwise_gate_errors':pairs,
            'policy':'Frozen fir03 coefficients. Integer recorder alignment from initial gate only. No gain/fractional-delay/validation-specific optimization. Gate fractional fits are diagnostic only.',
            'limits':'Same held-out corpus repeated in independent sessions; validation independent of training but not a newly randomized corpus. Predictions on failed gates are diagnostic, not qualified validation.'}
    write_json(ROOT/'thx-frozen-fir-validation.json',report)
    print(json.dumps(report,indent=2))

if __name__=='__main__':main()
