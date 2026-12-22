"""Qualify actual two-channel THX master-toggle capture; no FIR fitting."""
from route_probe import ROOT,np,write_json,sha
from analyze_route import read_wav,lag
from investigate_repeatability import norm_error
import datetime,json

def main():
    path=ROOT/'captures/thx_stereo_live1_physical.wav'
    meta=json.loads(path.with_suffix('.json').read_text())
    assert meta['requested_input_channels']==2 and meta['source_channel_mask']=='0x3'
    source=read_wav(ROOT/'probes'/meta['source_file']);data=read_wav(path)
    period=meta['period_frames'];base=source[:period]
    assert source.shape[1]==2 and period==240000
    offset=lag(data[:period+48000,0],base[:,0])%period
    events=json.loads((ROOT/'thx-stereo-live-events.json').read_text())
    parse=lambda x:datetime.datetime.fromisoformat(x.replace('Z','+00:00'))
    start=parse(meta['playback_start_utc'])
    event_s=[{**e,'source_seconds':(parse(e['utc'])-start).total_seconds()} for e in events]
    off=next(e['source_seconds'] for e in event_s if e['action']=='master_off')
    on=next(e['source_seconds'] for e in event_s if e['action']=='master_on_restored')
    out={'sha256':sha(path),'source_sha256':sha(ROOT/'probes'/meta['source_file']),
         'requested_input_channels':2,'source_mask':'0x3','alignment_frames':offset,
         'events':event_s,'periods':[],'endpoint_snapshots_unchanged':meta['endpoints_before']==meta['endpoints_after'],
         'statuses':meta['statuses'],'clipping_samples':meta['clipping_samples'],
         'state_labels_are_ui_observations_not_effective_dsp_state':True}
    crops=[]
    for i in range(meta['repeats']):
        x=data[offset+i*period:offset+(i+1)*period];assert len(x)==period
        crops.append(x)
        a,b=i*5,(i+1)*5
        if b<off-1:state='initial_on'
        elif a>off+1 and b<on-1:state='off'
        elif a>on+1:state='restored_on'
        else:state='transition_or_guard'
        left=x[28800:91200];right=x[136800:199200]
        row={'period':i+1,'source_start_seconds':a,'state':state,
             'error_vs_source':norm_error(x,base),'peak':float(np.max(abs(x))),
             'left_burst_ear_rms':np.sqrt(np.mean(left*left,axis=0)).tolist(),
             'right_burst_ear_rms':np.sqrt(np.mean(right*right,axis=0)).tolist(),
             'left_burst_opposite_peak':float(np.max(abs(left[:,1]))),
             'right_burst_opposite_peak':float(np.max(abs(right[:,0])))}
        out['periods'].append(row)
    groups={s:[i for i,r in enumerate(out['periods']) if r['state']==s] for s in ('initial_on','off','restored_on')}
    out['state_groups']=groups
    if groups['off']:
        ref=crops[groups['off'][0]]
        out['restored_on_vs_off_errors']=[norm_error(crops[i],ref) for i in groups['restored_on']]
    if groups['restored_on']:
        reference=crops[groups['restored_on'][0]]
        out['restored_on_repeat_errors']=[norm_error(crops[i],reference) for i in groups['restored_on'][1:]]
        # Test a simple memoryless stereo mixing explanation on held-out samples.
        train=np.r_[np.arange(28800,57600),np.arange(136800,165600)]
        test=np.r_[np.arange(57600,91200),np.arange(165600,199200)]
        matrix=np.linalg.lstsq(base[train],reference[train],rcond=None)[0]
        out['instantaneous_stereo_matrix_control']={
            'held_out_error':norm_error(base[test]@matrix,reference[test]),
            'interpretation':'Rejecting an instantaneous matrix does not distinguish filtered crossfeed from a virtual-speaker renderer.'}
    frame,ear=divmod(int(np.argmax(abs(data))),2)
    out['transition_peak']={'amplitude':float(abs(data).max()),'source_seconds':(frame-offset)/48000,
                            'ear_index':ear,'samples_above_0_25':int(np.count_nonzero(abs(data)>.25))}
    out['limits']=['State labels exclude one second around UTC UI events; transition timings are not sample-accurate.',
        'No acoustic measurement. A null stereo transform here does not prove every app or licensed THX mode has no stereo expansion.',
        'Source and render client request two channels; no independent driver-boundary channel-mask instrumentation.']
    write_json(ROOT/'thx-stereo-toggle-analysis.json',out)
    print(json.dumps(out,indent=2))

if __name__=='__main__':main()
