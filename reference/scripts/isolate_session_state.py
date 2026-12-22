"""Low-level live isolation: reopen capture only, then render only. No mic.

Requires surround already enabled, headphones removed and other audio stopped.
"""
from route_probe import ROOT,np,pa,wav,sha,write_json
from inspect_environment import endpoint_snapshot
from analyze_route import read_wav,lag
from investigate_repeatability import fraction_fit
import time,datetime

def main():
    root=ROOT/'captures';labels=['isolate_capture_1','isolate_capture_2','isolate_render_1','isolate_render_2']
    if any((root/f'{label}.wav').exists() for label in labels):raise RuntimeError('Isolation captures already exist')
    source_path=ROOT/'probes/route_lr_seed1532058.wav'
    source=read_wav(source_path).astype('<f4');before=endpoint_snapshot()
    chunks=[];flags=[];render_pos=0
    def record(data,frames,timing,status):
        chunks.append(data)
        if status:flags.append({'kind':'capture','status':status})
        return None,pa.paContinue
    def play(data,frames,timing,status):
        nonlocal render_pos
        indexes=(np.arange(frames)+render_pos)%len(source);render_pos+=frames
        if status:flags.append({'kind':'render','status':status})
        return source[indexes].tobytes(),pa.paContinue
    captures={};notes={}
    with pa.PyAudio() as audio:
        devices=list(audio.get_device_info_generator_by_host_api(host_api_type=pa.paWASAPI))
        render=next(d for d in devices if d['name']=='Speakers (7.1 Surround Sound)' and not d['isLoopbackDevice'])
        capture=next(d for d in devices if d['name']=='Headphones (Razer Hammerhead V3) [Loopback]' and d['isLoopbackDevice'])
        def open_render():
            return audio.open(format=pa.paFloat32,channels=8,rate=48000,output=True,
                output_device_index=render['index'],frames_per_buffer=480,stream_callback=play,start=False)
        def open_capture():
            return audio.open(format=pa.paFloat32,channels=2,rate=48000,input=True,
                input_device_index=capture['index'],frames_per_buffer=480,stream_callback=record)
        # Render remains active while only loopback is recreated.
        out=open_render();inp=None
        try:
            for i in (1,2):
                chunks=[];inp=open_capture()
                if i==1:out.start_stream()
                time.sleep(11)
                inp.stop_stream();inp.close();inp=None
                captures[f'isolate_capture_{i}']=b''.join(chunks)
        finally:
            if inp:inp.stop_stream();inp.close()
            out.stop_stream();out.close()
        time.sleep(1)
        # One input remains active while only render is recreated.
        chunks=[];inp=open_capture()
        try:
            for i in (1,2):
                render_pos=0;out=open_render()
                start=len(chunks)
                try:
                    out.start_stream();time.sleep(11)
                finally:out.stop_stream();out.close()
                end=len(chunks)
                captures[f'isolate_render_{i}']=b''.join(chunks[start:end])
                notes[f'isolate_render_{i}']={'continuous_capture_chunk_start':start,'continuous_capture_chunk_end':end}
                time.sleep(1)
        finally:inp.stop_stream();inp.close()
    after=endpoint_snapshot();results={'before':before,'after':after,'flags':flags,'comparisons':{}}
    for label,raw in captures.items():
        data=np.frombuffer(raw,dtype='<f4').reshape(-1,2);path=root/f'{label}.wav';wav(path,data,3)
        write_json(path.with_suffix('.json'),{'utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),
            'sha256':sha(path),'source_sha256':sha(source_path),'rate':48000,'format':'float32',
            'channel_mask':'0x3','frames':len(data),'peak':float(abs(data).max()),
            'clipping_samples':int(np.count_nonzero(abs(data)>=1)),'flags_entire_experiment':flags,
            'render':render,'capture':capture,'surround':'UI verified enabled; unchanged',
            'endpoints_before':before,'endpoints_after':after,**notes.get(label,{})})
        # Correlate against one source period; modulo chooses first fully available period.
        offset=lag(data[:300000,0],source[:,:2][:,0])%240000
        start=offset+240000+4800;end=offset+480000-4800
        if end>len(data):start-=240000;end-=240000
        results.setdefault('alignment',{})[label]={'source_period_start':offset,'analysis_start':start,'analysis_end':end}
        captures[label]=data[start:end].astype(np.float64)
    for kind in ('capture','render'):
        result,_=fraction_fit(captures[f'isolate_{kind}_2'],captures[f'isolate_{kind}_1'])
        results['comparisons'][f'reopen_{kind}_only']=result
    write_json(ROOT/'session-isolation-analysis.json',results)
    print(__import__('json').dumps(results['comparisons'],indent=2))

if __name__=='__main__':main()
