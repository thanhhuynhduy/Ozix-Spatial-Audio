"""Offline timing and state diagnostics. Does not estimate an FIR or play audio."""
from analyze_route import read_wav, aligned
from route_probe import ROOT, np, write_json, sha
import json

def norm_error(a,b):
    den=float(np.sum(b*b))
    return float(np.sqrt(np.sum((a-b)**2)/den)) if den>1e-20 else None

def fraction_fit(a,b):
    # Zero pad to avoid circular wrap. Minimize joint stereo error at unity gain.
    n=1<<(len(a)*2-1).bit_length()
    af=np.fft.rfft(a,n,axis=0);bf=np.fft.rfft(b,n,axis=0)
    w=2*np.pi*np.fft.rfftfreq(n)
    cross=np.sum(af*np.conj(bf),axis=1)
    weights=np.ones(len(w))*2;weights[[0,-1]]=1
    def cost(d):return -float(np.sum(weights*np.real(cross*np.exp(1j*w*d))))
    lo,hi=-.75,.75
    for _ in range(45):
        l=lo+(hi-lo)*.38196601125;r=lo+(hi-lo)*.61803398875
        if cost(l)<cost(r):hi=r
        else:lo=l
    d=(lo+hi)/2
    corrected=np.fft.irfft(af*np.exp(1j*w[:,None]*d),n,axis=0)[:len(a)]
    gain=float(np.sum(corrected*b)/np.sum(b*b))
    return {'delay_frames':d,'integer_error':norm_error(a,b),
            'fractional_error':norm_error(corrected,b),'gain_vs_reference':gain,
            'fractional_gain_corrected_error':norm_error(corrected/gain,b)},corrected

def compare(a,b):
    a,b,offset=aligned(a,b)
    result,corrected=fraction_fit(a,b)
    result['integer_alignment_frames']=offset
    result['windows']=[]
    # Reference-energy selection avoids unstable silence-only percentages.
    peak=max(float(np.mean(b[i:i+4800]**2)) for i in range(0,len(b)-4799,4800))
    for start in range(0,len(b)-4799,4800):
        end=start+4800;energy=float(np.mean(b[start:end]**2))
        if energy<peak*.01:continue
        local,_=fraction_fit(a[start:end],b[start:end])
        local.update(start_seconds=start/48000,
                     global_corrected_error=norm_error(corrected[start:end],b[start:end]))
        result['windows'].append(local)
    t=np.array([x['start_seconds'] for x in result['windows']])
    delays=np.array([x['delay_frames'] for x in result['windows']])
    if len(t)>1:
        slope,intercept=np.polyfit(t,delays,1)
        result['local_delay_trend']={'frames_per_second':float(slope),
            'apparent_ppm':float(slope/48000*1e6),
            'min_frames':float(delays.min()),'max_frames':float(delays.max()),
            'warning':'Diagnostic trend only; window edges and DSP changes can bias fractional fits.'}
    result['residual_by_100ms']=[{'start_seconds':i/48000,
        'residual_energy':float(np.sum((corrected[i:i+4800]-b[i:i+4800])**2)),
        'reference_energy':float(np.sum(b[i:i+4800]**2))} for i in range(0,len(b),4800)]
    return result

def main():
    names=['on1','on2','on3','off1','off2','off3']
    paths={name:ROOT/'captures'/f'{name}_physical.wav' for name in names}
    data={name:read_wav(p) for name,p in paths.items()}
    results={'input_sha256':{k:sha(v) for k,v in paths.items()},'comparisons':{}}
    for x,y in [('on2','on1'),('on3','on1'),('on3','on2'),('off2','off1'),('off3','off1')]:
        result=compare(data[x],data[y]);results['comparisons'][f'{x}_vs_{y}']=result
        print(x,y,json.dumps({k:v for k,v in result.items() if k not in ('windows','residual_by_100ms')}))
    results['limits']=['Offline diagnostics on existing data; no static FIR estimated.',
        'Fractional correction uses padded Fourier interpolation and unity gain; gain fit is reported separately.',
        'Local fits include finite-window boundary effects; trends are not hardware clock measurements.']
    write_json(ROOT/'repeatability-analysis.json',results)

if __name__=='__main__':main()
