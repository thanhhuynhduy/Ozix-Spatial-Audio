"""Compare repeated source periods within one continuous render/capture stream."""
from investigate_repeatability import fraction_fit, norm_error
from analyze_route import read_wav, lag
from route_probe import ROOT,np,write_json,sha
import argparse,json

def main():
    p=argparse.ArgumentParser();p.add_argument('label');args=p.parse_args()
    path=ROOT/'captures'/f'{args.label}_physical.wav'
    data=read_wav(path)
    src=read_wav(ROOT/'probes/route_lr_seed1532058.wav')[:,:2]
    offset=lag(data[:280000,0],src[:,0])
    # Leave 0.1 s margins to avoid ambiguous state at period boundaries.
    metadata=json.loads(path.with_suffix('.json').read_text())
    repeat_count=metadata.get('repeats',6)
    periods=[data[offset+i*240000+4800:offset+(i+1)*240000-4800] for i in range(repeat_count)]
    if any(len(x)!=230400 for x in periods):raise RuntimeError('Incomplete train')
    out={'label':args.label,'sha256':sha(path),'alignment_frames':offset,
         'note':f'Same exact 5-second source repeated {repeat_count} times without closing streams. No FIR fitting.',
         'comparisons':[]}
    for i in range(1,repeat_count):
        fit,_=fraction_fit(periods[i],periods[0]);fit['period']=i+1
        fit['segments']=[]
        # Steady central portions of each isolated channel burst.
        for label,start,end in [('left',48000,86400),('right',156000,194400)]:
            a=periods[i][start:end];b=periods[0][start:end]
            local,corrected=fraction_fit(a,b)
            # Compare broad spectral energy without estimating a transfer function.
            af=np.fft.rfft(a*np.hanning(len(a))[:,None],axis=0)
            bf=np.fft.rfft(b*np.hanning(len(b))[:,None],axis=0)
            f=np.fft.rfftfreq(len(a),1/48000)
            local['band_energy_ratio_db']={}
            for lo,hi in [(20,200),(200,2000),(2000,10000),(10000,20000)]:
                m=(f>=lo)&(f<hi)
                local['band_energy_ratio_db'][f'{lo}-{hi}']=float(10*np.log10(np.sum(abs(af[m])**2)/np.sum(abs(bf[m])**2)))
            fit['segments'].append({'input':label,**local})
        out['comparisons'].append(fit)
        print(args.label,i+1,json.dumps(fit))
    write_json(ROOT/f'{args.label}-analysis.json',out)

if __name__=='__main__':main()
