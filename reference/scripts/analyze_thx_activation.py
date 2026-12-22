"""Compare pre/post live master toggle; no response fitting."""
from analyze_thx import ROOT,np,write_json,sha,read_wav,lag,norm_error
import json,datetime

def main():
    p=ROOT/'captures/thx_live_toggle_physical.wav';m=json.loads(p.with_suffix('.json').read_text())
    a=read_wav(p);s=read_wav(ROOT/'probes'/m['source_file']);period=m['period_frames']
    offset=lag(a[:period+48000,0],s[:period,0])%period
    crops=[a[offset+i*period:offset+(i+1)*period] for i in range(8)]
    out={'sha256':sha(p),'playback_start_utc':m['playback_start_utc'],
        'events':json.loads((ROOT/'thx-live-events.json').read_text()),'periods':[]}
    for i,x in enumerate(crops):
        row={'period':i+1,'source_start_seconds':i*7,'peak':float(abs(x).max()),
             'error_vs_period1':norm_error(x,crops[0]),'channels':[]}
        for j,ch in enumerate(['FL','FR','FC','LFE','RL','RR','SL','SR']):
            z=x[24000+j*36000:48000+j*36000]
            row['channels'].append({'input':ch,'ear_rms':np.sqrt(np.mean(z*z,axis=0)).tolist()})
        out['periods'].append(row)
    out['post_toggle_period8_vs7_error']=norm_error(crops[7],crops[6])
    out['limits']=['UTC event timings are UI action observations, not sample-accurate DSP transition markers.',
        'Whole-period error includes filter tails; channel RMS uses fixed source slots, not fitted FIRs.',
        'Successful activation in this session does not establish a universal startup workaround.']
    write_json(ROOT/'thx-activation-analysis.json',out)
    print('post-toggle repeat error',out['post_toggle_period8_vs7_error'])
    print('events',out['events'])
    print([(x['period'],x['peak'],x['channels'][0]['ear_rms']) for x in out['periods']])

if __name__=='__main__':main()
