"""One persistent low-level stereo session with qualification and held-out data.

Never opens a microphone or changes system settings. No FIR is fitted here.
"""
from route_probe import ROOT,np,pa,wav,sha,write_json
from inspect_environment import endpoint_snapshot
from analyze_route import lag
from investigate_repeatability import norm_error
import time,datetime,argparse

RATE=48000; PERIOD=144000; LEVEL=10**(-60/20)

def gate():
    rng=np.random.default_rng(20261222);x=np.zeros((PERIOD,2),dtype=np.float32)
    x[24000:48000,0]=rng.uniform(-LEVEL,LEVEL,24000)
    x[84000:108000,1]=rng.uniform(-LEVEL,LEVEL,24000)
    return x

def corpus():
    blocks=[];segments=[];pos=0
    def add(name,x,**extra):
        nonlocal pos
        blocks.append(x.astype('<f4'));segments.append({'name':name,'start':pos,'frames':len(x),**extra});pos+=len(x)
    silence=lambda seconds:np.zeros((int(RATE*seconds),2),dtype=np.float32)
    g=gate();add('pre_gate',np.tile(g,(3,1)),period=PERIOD)
    add('settle_before_train',silence(1))
    # Keep every probe boundary at the same phase of the 480-frame render blocks.
    n=61440;rng=np.random.default_rng(73191)
    for channel in (0,1):
        spectrum=np.exp(1j*rng.uniform(-np.pi,np.pi,n//2+1));spectrum[[0,-1]]=0
        z=np.fft.irfft(spectrum,n);z*=LEVEL/np.max(abs(z))
        x=np.zeros((n*6,2));x[:,channel]=np.tile(z,6)
        add('train_'+str(channel),x,period=n,repeats=6,input_channel=channel)
        add('train_tail_'+str(channel),silence(1))
    add('middle_gate',np.tile(g,(3,1)),period=PERIOD)
    add('settle_before_validation',silence(1))
    rng=np.random.default_rng(990182)
    x=silence(5);x[24000:216000]=rng.uniform(-LEVEL,LEVEL,(192000,2))
    add('heldout_noise',x,seed=990182)
    t=np.arange(RATE*4)/RATE;f0,f1=20,20000
    phase=2*np.pi*f0*4/np.log(f1/f0)*(np.exp(t/4*np.log(f1/f0))-1)
    x=silence(5);x[24000:216000,0]=LEVEL*np.sin(phase)
    x[24000:216000,1]=LEVEL*.7*np.sin(phase[::-1]+.37)
    add('heldout_sweep',x)
    add('final_gate',np.tile(g,(3,1)),period=PERIOD)
    add('final_tail',silence(1))
    assert all(s['start']%480==0 and s['frames']%480==0 for s in segments)
    return np.concatenate(blocks),segments

def qualify(data):
    g=gate();offset=lag(data[:PERIOD+24000,0],g[:,0])%PERIOD
    cycles=[data[offset+i*PERIOD:offset+(i+1)*PERIOD] for i in range(3)]
    if any(len(x)!=PERIOD for x in cycles):return {'accepted':False,'reason':'incomplete'}
    errors=[norm_error(x,cycles[0]) for x in cycles[1:]]
    left=np.sqrt(np.mean(cycles[-1][27000:45000]**2,axis=0))
    right=np.sqrt(np.mean(cycles[-1][87000:105000]**2,axis=0))
    cross=[float(left[1]/max(left[0],1e-20)),float(right[0]/max(right[1],1e-20))]
    return {'accepted':bool(min(cross)>.03 and max(errors)<.005 and np.max(abs(data))<.05),
        'repeat_errors':errors,'cross_ear_ratios':cross,'offset':offset,
        'thresholds':{'minimum_cross_ear_ratio':.03,'maximum_repeat_error':.005,'maximum_peak':.05}}

def main():
    parser=argparse.ArgumentParser();parser.add_argument('label');args=parser.parse_args();label=args.label
    if not label.replace('_','').isalnum():parser.error('Invalid label')
    path=ROOT/'captures'/f'{label}_physical.wav'
    if path.exists():raise RuntimeError('Capture already exists')
    measured,segments=corpus()
    # Exercise the complete content sequence before the measured pass; avoid
    # mistaking a quiet repeated gate for content-independent state convergence.
    warmup_frames=len(measured)
    plan=np.concatenate((measured,measured))
    segments=[{**s,'start':s['start']+warmup_frames} for s in segments]
    g=gate();before=endpoint_snapshot()
    records=[];emitted=[];flags=[];state={'phase':'qualify','pos':0,'output_frames':0};report={}
    def record(data,frames,timing,status):
        records.append(data)
        if status:flags.append({'kind':'capture','status':status})
        return None,pa.paContinue
    def play(data,frames,timing,status):
        if state.pop('switch_requested',False):state.update(phase='schedule',pos=0)
        phase=state['phase'];pos=state['pos']
        if phase=='qualify':x=g[(np.arange(frames)+pos)%len(g)]
        else:
            if 'schedule_start_output_frame' not in state:state['schedule_start_output_frame']=state['output_frames']
            x=np.zeros((frames,2),dtype=np.float32);available=max(0,min(frames,len(plan)-pos))
            if available:x[:available]=plan[pos:pos+available]
        raw=x.astype('<f4').tobytes();emitted.append(raw)
        state['pos']=pos+frames;state['output_frames']+=frames
        if status:flags.append({'kind':'render','status':status})
        return raw,pa.paContinue
    with pa.PyAudio() as audio:
        devices=list(audio.get_device_info_generator_by_host_api(host_api_type=pa.paWASAPI))
        render=next(d for d in devices if d['name']=='Speakers (THX Spatial)' and not d['isLoopbackDevice'])
        capture=next(d for d in devices if d['name']=='Headphones (Razer Hammerhead V3) [Loopback]' and d['isLoopbackDevice'])
        inp=audio.open(format=pa.paFloat32,channels=2,rate=RATE,input=True,input_device_index=capture['index'],frames_per_buffer=480,stream_callback=record)
        out=None
        try:
            out=audio.open(format=pa.paFloat32,channels=2,rate=RATE,output=True,output_device_index=render['index'],frames_per_buffer=480,stream_callback=play)
            deadline=time.monotonic()+150
            while True:
                time.sleep(3)
                data=np.frombuffer(b''.join(records),dtype='<f4').reshape(-1,2)
                if len(data)<PERIOD*4:continue
                q=qualify(data[-PERIOD*4:]);report={'phase':'qualification','gate':q,'flags':flags}
                write_json(ROOT/f'{label}-state.json',report)
                if q['accepted'] and not flags:break
                if time.monotonic()>deadline:raise RuntimeError('Unable to qualify active stable spatial state')
            state['switch_requested']=True
            while state['phase']!='schedule':time.sleep(.01)
            while state['pos']<len(plan):
                time.sleep(1)
                write_json(ROOT/f'{label}-state.json',{'phase':'locked_acquisition','seconds':state['pos']/RATE,'total_seconds':len(plan)/RATE})
            time.sleep(1)
        finally:
            if out:out.stop_stream();out.close()
            inp.stop_stream();inp.close()
    after=endpoint_snapshot();data=np.frombuffer(b''.join(records),dtype='<f4').reshape(-1,2)
    source=np.frombuffer(b''.join(emitted),dtype='<f4').reshape(-1,2)
    source_path=ROOT/'probes'/f'{label}_source.wav';wav(source_path,source,3);wav(path,data,3)
    meta={'utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'sha256':sha(path),
        'source_file':source_path.name,'source_sha256':sha(source_path),'rate':RATE,'format':'float32','channel_mask':'0x3',
        'requested_input_channels':2,'source_peak':float(abs(source).max()),'peak':float(abs(data).max()),
        'clipping_samples':int(np.count_nonzero(abs(data)>=1)),'flags':flags,'render':render,'capture':capture,
        'endpoints_before':before,'endpoints_after':after,'initial_qualification':report,
        'schedule_start_output_frame':state['schedule_start_output_frame'],'segments':segments,
        'warmup_frames':warmup_frames,
        'training_seed':73191,'gate_seed':20261222,'heldout_noise_seed':990182,
        'policy':'No settings or stream activation changes after qualification; fit only if all recorded gate checks pass.'}
    write_json(path.with_suffix('.json'),meta);write_json(ROOT/f'{label}-state.json',{'phase':'captured','peak':meta['peak'],'frames':len(data)})
    print('Captured',label,meta['peak'],flags,flush=True)

if __name__=='__main__':main()
