"""Offline session gate diagnostics; never fits coefficients or alters recordings."""
from route_probe import ROOT,np,sha,write_json
from analyze_route import read_wav
from investigate_repeatability import fraction_fit,norm_error
import argparse,json

def main():
    parser=argparse.ArgumentParser();parser.add_argument('labels',nargs='+');args=parser.parse_args()
    results=[]
    for label in args.labels:
        path=ROOT/'captures'/f'{label}_physical.wav'
        meta=json.loads(path.with_suffix('.json').read_text())
        report=json.loads((ROOT/f'{label}-fir-report.json').read_text())
        assert sha(path)==meta['sha256']==report['capture_sha256']
        data=read_wav(path);offset=report['recorder_alignment_frames']
        y=data[offset:] if offset>=0 else np.pad(data,((-offset,0),(0,0)))
        groups=[];waves=[];origin=meta['schedule_start_output_frame']
        for s in meta['segments']:
            if not s['name'].endswith('gate'):continue
            start=origin+s['start'];period=s['period']
            waves.append(y[start+period:start+2*period])
            groups.append({'name':s['name'],'source_start_frame':start,'render_block_phase_480':start%480})
        comparisons={}
        for a,b in ((1,0),(2,0),(2,1)):
            diagnostic,_=fraction_fit(waves[a],waves[b])
            comparisons[groups[a]['name']+'_vs_'+groups[b]['name']]=diagnostic
        results.append({'label':label,'capture_sha256':sha(path),'groups':groups,'comparisons':comparisons,
                        'qualified':report['qualified']})
    write_json(ROOT/'thx-fir-stability-analysis.json',{'sessions':results,
        'limits':['480 is the requested render callback size, not a proven internal THX processing block.',
                  'Fractional delay and gain fits are diagnostics only; they do not relax qualification or tune held-out predictions.']})
    print(json.dumps(results,indent=2))

if __name__=='__main__':main()
