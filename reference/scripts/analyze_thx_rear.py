"""Within-stream sensitivity to a single rear speaker gain; not FIR estimation."""
from route_probe import ROOT,np,write_json,sha
from analyze_route import read_wav,lag
from investigate_repeatability import norm_error
import json,datetime,argparse

def main():
    p=argparse.ArgumentParser();p.add_argument('label');args=p.parse_args()
    path=ROOT/'captures'/f'{args.label}_physical.wav';meta=json.loads(path.with_suffix('.json').read_text())
    source=read_wav(ROOT/'probes'/meta['source_file']);data=read_wav(path);period=meta['period_frames']
    offset=lag(data[:period+48000,0],source[:period,0])%period
    parse=lambda x:datetime.datetime.fromisoformat(x.replace('Z','+00:00'))
    start=parse(meta['playback_start_utc']);events=[e for e in json.loads((ROOT/'thx-control-events.json').read_text()) if e['capture']==args.label]
    for e in events:e['source_seconds']=(parse(e['utc'])-start).total_seconds()
    out={'sha256':sha(path),'events':events,'periods':[],'alignment_frames':offset}
    baseline=data[offset:offset+period]
    for i in range(meta['repeats']):
        x=data[offset+i*period:offset+(i+1)*period];assert len(x)==period
        row={'period':i+1,'start_seconds':i*period/48000,'error_vs_period1':norm_error(x,baseline),
             'peak':float(abs(x).max())}
        if meta['corpus']=='lr':
            row['rms_left_input']=np.sqrt(np.mean(x[28800:91200]**2,axis=0)).tolist()
            row['rms_right_input']=np.sqrt(np.mean(x[136800:199200]**2,axis=0)).tolist()
        else:
            row['channels']=[{'input':ch,'ear_rms':np.sqrt(np.mean(x[24000+j*36000:48000+j*36000]**2,axis=0)).tolist()} for j,ch in enumerate(['FL','FR','FC','LFE','RL','RR','SL','SR'])]
        out['periods'].append(row)
    out['limits']=['UI events have timing uncertainty; discard periods spanning changes.',
        'A null result is inconclusive without an effective channel-specific positive control.',
        'Nonzero calibration sensitivity alone does not identify a unique internal upmix structure.']
    write_json(ROOT/f'{args.label}-analysis.json',out)
    print(json.dumps(out,indent=2))

if __name__=='__main__':main()
