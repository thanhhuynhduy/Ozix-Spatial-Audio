"""Summarize THX route-control captures without FIR estimation."""
from route_probe import ROOT,np,write_json,sha
from analyze_route import read_wav,lag
from investigate_repeatability import norm_error
import json

def main():
    result={'captures':{},'comparisons':{}};aligned={}
    for path in sorted((ROOT/'captures').glob('thx_*_physical.wav')):
        meta=json.loads(path.with_suffix('.json').read_text())
        source=read_wav(ROOT/'probes'/meta['source_file']);data=read_wav(path)
        period=meta.get('period_frames',240000)
        offset=lag(data[:period+48000,0],source[:period,0])%period
        count=meta['repeats'];cropped=data[offset:offset+period*count]
        if len(cropped)<period*count:raise RuntimeError('Incomplete capture: '+path.name)
        row={'sha256':sha(path),'source_sha256':sha(ROOT/'probes'/meta['source_file']),
            'alignment_frames':offset,'peak':meta['peak'],'flags':meta['statuses'],
            'clipping_samples':meta['clipping_samples'],
            'endpoint_snapshots_unchanged':meta['endpoints_before']==meta['endpoints_after'],
            'corpus':meta.get('corpus','lr')}
        if row['corpus']=='lr':
            row['error_vs_source_lr']=norm_error(cropped,source[:,:2])
            a=cropped[period:2*period];b=cropped[:period]
            row['period2_vs_period1_error']=norm_error(a,b)
        else:
            row['period_errors_vs_first']=[norm_error(cropped[i*period:(i+1)*period],cropped[:period]) for i in range(1,count)]
            row['isolated_channel_output']=[]
            for i,ch in enumerate(['FL','FR','FC','LFE','RL','RR','SL','SR']):
                start=period+24000+i*36000;end=start+24000
                ears=np.sqrt(np.mean(cropped[start:end]**2,axis=0))
                inp=float(np.sqrt(np.mean(source[start:end,i]**2)))
                row['isolated_channel_output'].append({'input':ch,'ear_rms':ears.tolist(),
                    'ear_rms_relative_to_input_db':[float(20*np.log10(x/inp)) if x>0 else None for x in ears]})
        result['captures'][path.stem]=row;aligned[path.stem]=cropped
    for name in aligned:
        if name=='thx_spatial_default1_physical' or result['captures'][name]['corpus']!='lr':continue
        ref='thx_spatial_default1_physical'
        if ref in aligned:
            a,b=aligned[name],aligned[ref];n=min(len(a),len(b))
            result['comparisons'][name+'_vs_spatial_default1']={'relative_error':norm_error(a[:n],b[:n])}
    ref='thx_channels_spatial1_physical'
    if ref in aligned:
        for name,a in aligned.items():
            if name==ref or result['captures'][name]['corpus']!='channels':continue
            b=aligned[ref];n=min(len(a),len(b))
            result['comparisons'][name+'_vs_channels_spatial1']={'relative_error_first_three_periods':norm_error(a[:n],b[:n])}
    write_json(ROOT/'thx-analysis.json',result)
    print(json.dumps(result,indent=2))

if __name__=='__main__':main()
