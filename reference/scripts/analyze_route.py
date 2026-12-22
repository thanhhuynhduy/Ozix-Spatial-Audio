"""Align route-gate captures; report waveform differences, not perceptual scores."""
from route_probe import ROOT, np, write_json, sha
import struct

def read_wav(path):
    raw=path.read_bytes();pos=12;channels=None
    while pos+8<=len(raw):
        tag=raw[pos:pos+4];size=struct.unpack_from('<I',raw,pos+4)[0]
        if tag==b'fmt ':channels=struct.unpack_from('<H',raw,pos+10)[0]
        if tag==b'data':return np.frombuffer(raw[pos+8:pos+8+size],dtype='<f4').reshape(-1,channels).astype(np.float64)
        pos+=8+size+(size%2)
    raise ValueError('No data')

def lag(a,b):
    n=1<<(len(a)+len(b)-1).bit_length()
    c=np.fft.irfft(np.fft.rfft(a,n)*np.conj(np.fft.rfft(b,n)),n)
    i=int(np.argmax(np.abs(c)))
    return i if i<=len(a) else i-n

def aligned(a,b):
    offset=lag(a[:,0],b[:,0])
    aa=a[max(offset,0):];bb=b[max(-offset,0):]
    n=min(len(aa),len(bb));return aa[:n],bb[:n],offset

def main():
    all_paths=sorted((ROOT/'captures').glob('*.wav'))
    # This report covers only the original six single-period route-gate runs.
    paths=[p for p in all_paths if p.stem in {f'{s}{i}_{k}' for s in ('on','off') for i in (1,2,3) for k in ('physical','virtual')}]
    captures={p.stem:read_wav(p) for p in paths}
    results={'captures':{p.stem:{'sha256':sha(p),'frames':len(captures[p.stem]),
        'peak':float(np.max(np.abs(captures[p.stem])))} for p in paths},'comparisons':{}}
    source=read_wav(ROOT/'probes/route_lr_seed1532058.wav')[:,:2]
    for name,data in captures.items():
        if not name.endswith('physical'):continue
        a,b,offset=aligned(data,source)
        results['comparisons'][name+'_vs_source']={'alignment_frames':offset,
            'alignment_seconds':offset/48000,'relative_waveform_error':float(np.linalg.norm(a-b)/np.linalg.norm(b))}
    on1=captures['on1_physical']
    for name,data in captures.items():
        if name=='on1_physical' or not name.endswith('physical'):continue
        a,b,offset=aligned(data,on1)
        results['comparisons'][name+'_vs_on1']={'alignment_frames':offset,
            'relative_waveform_difference':float(np.linalg.norm(a-b)/np.linalg.norm(b))}
    results['limits']=['Alignment includes capture start offset; it is not measured DSP latency.',
        'Only FL/FR excitation; channel mask at application input is not independently verified.',
        'Waveform differences do not establish acoustic calibration or perceptual equivalence.']
    write_json(ROOT/'route-analysis.json',results)
    write_json(ROOT/'captures/index.json',{'captures':[{'file':p.name,'sha256':sha(p),
        'sidecar':p.with_suffix('.json').name} for p in all_paths]})
    print(__import__('json').dumps(results,indent=2))

if __name__=='__main__':main()
