"""Transient control analysis; no FIR estimation or sound playback."""
from route_probe import ROOT,np,write_json,sha
from analyze_route import read_wav,lag
import json

def summary(label):
    path=ROOT/'captures'/f'{label}_physical.wav';meta=json.loads(path.with_suffix('.json').read_text())
    data=read_wav(path);source=read_wav(ROOT/'probes'/meta['source_file'])
    peak=float(abs(data).max());frame,ear=divmod(int(np.argmax(abs(data))),2)
    period=meta['period_frames'];offset=None
    if np.any(source):offset=lag(data[:period+48000,0],source[:period,0])%period
    equal=abs(data)==peak
    longest=[]
    for channel in range(2):
        z=np.r_[False,equal[:,channel],False].astype(int);d=np.diff(z)
        starts=np.flatnonzero(d==1);ends=np.flatnonzero(d==-1)
        longest.append(int(max(ends-starts,default=0)))
    result={'sha256':sha(path),'source_sha256':sha(ROOT/'probes'/meta['source_file']),
        'source_peak':float(abs(source).max()),'capture_peak':peak,'peak_ear':ear,
        'peak_capture_seconds':frame/48000,'alignment_frames':offset,
        'peak_source_seconds':(frame-offset)/48000 if offset is not None else None,
        'samples_above_0_25':int(np.count_nonzero(abs(data)>.25)),
        'exact_absolute_peak_sample_count':int(np.count_nonzero(equal)),
        'longest_exact_absolute_peak_run_per_ear':longest,
        'peak_per_ear':np.max(abs(data),axis=0).tolist(),
        'clipping_samples_at_unity':meta['clipping_samples'],'status_flags':meta['statuses'],
        'endpoints_unchanged':meta['endpoints_before']==meta['endpoints_after']}
    if offset is not None:
        result['period_peaks']=[float(abs(data[offset+i*period:offset+(i+1)*period]).max()) for i in range(meta['repeats'])]
    return result

def main():
    out={'captures':{label:summary(label) for label in ('thx_stereo_live1','thx_silence_toggle1','thx_low_toggle1')},
         'events':json.loads((ROOT/'thx-control-events.json').read_text()),
         'limits':['One silence control and one low-level toggle sequence; not matched state or sample-accurate switch-phase repetitions.',
                   'Repeated peak plateaus suggest saturation but do not identify a limiter or internal numeric cause.']}
    write_json(ROOT/'thx-controls-analysis.json',out)
    print(json.dumps(out,indent=2))

if __name__=='__main__':main()
