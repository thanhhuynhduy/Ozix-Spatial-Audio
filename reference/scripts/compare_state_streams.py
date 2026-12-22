"""Check steady periods across independently opened streams at unchanged DSP mode."""
from analyze_state_train import read_wav,lag,ROOT,np,write_json,sha,fraction_fit
from investigate_repeatability import compare
import json

def main():
    source=read_wav(ROOT/'probes/route_lr_seed1532058.wav')[:,:2]
    paths={k:ROOT/'captures'/f'state_on_{k}_physical.wav' for k in ('a','b')}
    data={k:read_wav(v) for k,v in paths.items()}
    offsets={k:lag(v[:280000,0],source[:,0]) for k,v in data.items()}
    result={'sha256':{k:sha(v) for k,v in paths.items()},'offsets':offsets,'steady_periods':[]}
    for period in (1,5):
        crops={k:v[offsets[k]+period*240000+4800:offsets[k]+(period+1)*240000-4800] for k,v in data.items()}
        a,b=crops['b'],crops['a'];fit,_=fraction_fit(a,b)
        fit['period']=period+1
        fit['per_ear']=[fraction_fit(a[:,ear:ear+1],b[:,ear:ear+1])[0] for ear in range(2)]
        A=np.fft.rfft(a,axis=0);B=np.fft.rfft(b,axis=0)
        f=np.fft.rfftfreq(len(a),1/48000);D=A-B
        fit['residual_bands']=[]
        for lo,hi in [(0,200),(200,2000),(2000,10000),(10000,20000),(20000,24001)]:
            m=(f>=lo)&(f<hi)
            fit['residual_bands'].append({'hz':[lo,hi],
                'residual_energy_share':float(np.sum(abs(D[m])**2)/np.sum(abs(D)**2)),
                'relative_error':float(np.sqrt(np.sum(abs(D[m])**2)/np.sum(abs(B[m])**2)))})
        result['steady_periods'].append(fit)
    result['endpoint_volume_unchanged']={}
    for k in ('a','b'):
        sidecar=json.loads(paths[k].with_suffix('.json').read_text())
        result['endpoint_volume_unchanged'][k]=sidecar['endpoints_before']==sidecar['endpoints_after']
        result.setdefault('endpoint_snapshots',{})[k]=sidecar['endpoints_before']
    result['interpretation_limits']=['No process restart or hardware clock measurement performed.',
        'Stream recreation is associated with a changed response; exact internal DSP mechanism remains unknown.',
        'Nominal 48 kHz formats and no observed drift cannot exclude every internal sample-rate converter.']
    write_json(ROOT/'state-stream-comparison.json',result)
    print(json.dumps(result,indent=2))

if __name__=='__main__':main()
