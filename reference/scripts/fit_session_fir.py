"""Session-qualified 2x2 FIR identification and untouched held-out prediction."""
from fir_session import ROOT,np,PERIOD,gate,corpus,qualify
from route_probe import write_json,sha,wav
from analyze_route import read_wav,lag
from investigate_repeatability import norm_error
import json,argparse

TAPS=16384; PREFIX=1024

def identify(source,y,segments,origin):
    h=np.zeros((TAPS,2,2));tails=[]
    for s in segments:
        if not s['name'].startswith('train_') or 'period' not in s:continue
        n=s['period'];start=origin+s['start'];channel=s['input_channel']
        x=source[start:start+n,channel]
        # Discard two settling periods; only the four later training periods fit H.
        ys=np.mean([y[start+i*n:start+(i+1)*n] for i in range(2,6)],axis=0)
        X=np.fft.rfft(x);Y=np.fft.rfft(ys,axis=0)
        power=abs(X)**2;valid=power>np.max(power)*1e-12
        H=np.zeros_like(Y);H[valid]=Y[valid]*np.conj(X[valid,None])/(power[valid,None]+np.max(power)*1e-12)
        # DC and Nyquist were unexcited. Smooth-boundary extrapolation is explicit,
        # not a measurement at those two frequencies; validation excludes that claim.
        H[0]=(4*H[1]-6*H[2]+4*H[3]-H[4]).real
        H[-1]=(4*H[-2]-6*H[-3]+4*H[-4]-H[-5]).real
        impulse=np.fft.irfft(H,n,axis=0)
        h[:,:,channel]=impulse[:TAPS]
        tails.append({'input':channel,'discarded_energy_fraction':float(np.sum(impulse[TAPS:]**2)/np.sum(impulse**2))})
    return h,tails

def predict(source,h,start,frames):
    first=start-(len(h)-1)
    x=source[max(first,0):start+frames]
    if first<0:x=np.pad(x,((-first,0),(0,0)))
    n=1<<(len(x)+len(h)-2).bit_length();X=np.fft.rfft(x,n,axis=0)
    H=np.fft.rfft(h,n,axis=0)
    y=np.fft.irfft(np.sum(X[:,:,None]*H.transpose(0,2,1),axis=1),n,axis=0)
    return y[len(h)-1:len(h)-1+frames]

def gate_check(y,segments,origin):
    results=[];reference=None
    for s in segments:
        if not s['name'].endswith('gate'):continue
        start=origin+s['start'];cycles=[y[start+i*PERIOD:start+(i+1)*PERIOD] for i in range(3)]
        # Discard first cycle for inter-group comparison; previous content differs.
        representative=cycles[1]
        if reference is None:reference=representative
        left=np.sqrt(np.mean(representative[27000:45000]**2,axis=0))
        right=np.sqrt(np.mean(representative[87000:105000]**2,axis=0))
        cross=[float(left[1]/max(left[0],1e-20)),float(right[0]/max(right[1],1e-20))]
        repeat=norm_error(cycles[2],cycles[1]);drift=norm_error(representative,reference)
        results.append({'name':s['name'],'repeat_error':repeat,'error_vs_pre_gate':drift,'cross_ear_ratios':cross,
                        'accepted':bool(repeat<.005 and drift<.005 and min(cross)>.03)})
    return results

def self_test():
    plan,segments=corpus();h=np.zeros((TAPS,2,2))
    h[1024,0,0]=.8;h[1030,1,0]=.2;h[1026,1,1]=.7;h[1042,0,1]=-.15
    y=predict(np.pad(plan,((TAPS-1,0),(0,0))),h,TAPS-1,len(plan))
    assert all(c['accepted'] for c in gate_check(y,segments,0))
    changed=y.copy()
    middle=next(s for s in segments if s['name']=='middle_gate')
    changed[middle['start']:middle['start']+middle['frames']]*=1.02
    assert not all(c['accepted'] for c in gate_check(changed,segments,0))
    fitted,_=identify(plan,y,segments,0)
    # DC/Nyquist are deliberately unexcited; truncated recovery has a small reserve.
    errors=[]
    for s in segments:
        if s['name'].startswith('heldout'):
            prediction=predict(plan,fitted,s['start'],s['frames'])
            errors.append(norm_error(prediction,y[s['start']:s['start']+s['frames']]))
    assert max(errors)<.002,errors
    print('Synthetic held-out prediction checks:',errors)

def main():
    parser=argparse.ArgumentParser();parser.add_argument('label',nargs='?');parser.add_argument('--self-test',action='store_true');args=parser.parse_args()
    if args.self_test:self_test();return
    path=ROOT/'captures'/f'{args.label}_physical.wav';meta=json.loads(path.with_suffix('.json').read_text())
    source_path=ROOT/'probes'/meta['source_file'];source=read_wav(source_path);data=read_wav(path)
    assert sha(path)==meta['sha256'] and sha(source_path)==meta['source_sha256']
    peak_lag=lag(data[:PERIOD+48000,0],source[:PERIOD,0]);offset=peak_lag-PREFIX
    y=data[offset:] if offset>=0 else np.pad(data,((-offset,0),(0,0)))
    origin=meta['schedule_start_output_frame'];segments=meta['segments']
    checks=gate_check(y,segments,origin)
    report={'capture_sha256':sha(path),'source_sha256':sha(source_path),'recorder_alignment_frames':offset,
        'intentional_model_prefix_frames':PREFIX,'gate_checks':checks,'tap_count':TAPS,
        'sample_rate':48000,'scope':'Only this unchanged stereo session at -60 dBFS; no perceptual or universal equivalence claim.'}
    accepted=all(c['accepted'] for c in checks) and not meta['flags'] and meta['endpoints_before']==meta['endpoints_after'] and meta['peak']<.05
    report['qualified']=accepted
    report['frequency_boundary_policy']='DC/Nyquist unexcited; cubic smooth extrapolation from neighboring measured bins. No accuracy claim at those boundaries.'
    if not accepted:
        write_json(ROOT/f'{args.label}-fir-report.json',report);print(json.dumps(report,indent=2));return
    h,tails=identify(source,y,segments,origin);report['truncation']=tails;report['heldout']=[]
    for s in segments:
        if not s['name'].startswith('heldout'):continue
        start=origin+s['start'];frames=s['frames'];pred=predict(source,h,start,frames);actual=y[start:start+frames]
        report['heldout'].append({'name':s['name'],'relative_error':norm_error(pred,actual),
            'per_ear_relative_error':[norm_error(pred[:,i],actual[:,i]) for i in range(2)],
            'maximum_absolute_error':float(abs(pred-actual).max()),'captured_peak':float(abs(actual).max()),
            'policy':'No validation-specific delay, gain correction, coefficient fitting or parameter selection.'})
    folder=ROOT/'models';folder.mkdir(exist_ok=True)
    model_path=folder/f'{args.label}_2x2.npz';np.savez(model_path,fir=h,sample_rate=48000,prefix_frames=PREFIX)
    report['model']={'file':str(model_path.relative_to(ROOT)),'sha256':sha(model_path),
                     'array_order':'tap, output ear [L,R], input [L,R]'}
    for channel in range(2):wav(folder/f'{args.label}_input{channel}.wav',h[:,:,channel],3)
    write_json(ROOT/f'{args.label}-fir-report.json',report);print(json.dumps(report,indent=2))

if __name__=='__main__':main()
