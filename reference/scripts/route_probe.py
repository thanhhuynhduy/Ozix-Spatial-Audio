"""Low-level Windows route gate, not a DSP coefficient estimation tool.

Run with Python 3.15 and reference/tools containing numpy and PyAudioWPatch.
Explicit render selection; only WASAPI loopbacks may be recorded. No mic input.
"""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import argparse, datetime, hashlib, json, struct, time
import numpy as np
import pyaudiowpatch as pa

def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2) + '\n', encoding='utf-8')

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def wav(path, data, mask):
    path.parent.mkdir(parents=True, exist_ok=True)
    channels=data.shape[1]
    # WAVEFORMATEXTENSIBLE, IEEE float subformat, explicit channel mask.
    fmt=struct.pack('<HHIIHHHHI', 0xfffe,channels,48000,48000*channels*4,channels*4,32,22,32,mask)
    fmt+=struct.pack('<IHH8s',3,0,0x10,b'\x80\x00\x00\xaa\x00\x38\x9b\x71')
    raw=data.astype('<f4').tobytes()
    body=b'WAVEfmt '+struct.pack('<I',len(fmt))+fmt+b'data'+struct.pack('<I',len(raw))+raw
    path.write_bytes(b'RIFF'+struct.pack('<I',len(body))+body)

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--label')
    parser.add_argument('--inventory', action='store_true')
    parser.add_argument('--repeats', type=int, default=1)
    parser.add_argument('--render', default='Speakers (7.1 Surround Sound)',
                        choices=['Speakers (7.1 Surround Sound)','Speakers (THX Spatial)'])
    parser.add_argument('--corpus', choices=['lr','channels','silence'],default='lr')
    parser.add_argument('--peak-dbfs',type=float,default=-30)
    parser.add_argument('--input-channels',type=int,choices=[2,8],default=8)
    args=parser.parse_args()
    with pa.PyAudio() as audio:
        devices=list(audio.get_device_info_generator_by_host_api(host_api_type=pa.paWASAPI))
        inventory={'utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),
                   'python':sys.version,'pyaudiowpatch':pa.__version__,
                   'numpy':np.__version__,'portaudio':pa.get_portaudio_version_text(),
                   'wasapi':audio.get_host_api_info_by_type(pa.paWASAPI),'devices':devices}
        write_json(ROOT/('thx-wasapi-inventory.json' if args.render=='Speakers (THX Spatial)' else 'wasapi-inventory.json'),inventory)
        if args.inventory:
            print(json.dumps(inventory,indent=2));return
        if not args.label or not args.label.replace('_','').isalnum():
            parser.error('A unique alphanumeric label is required')
        if not 1 <= args.repeats <= 16:parser.error('repeats must be 1..16')
        if not np.isfinite(args.peak_dbfs) or not -90<=args.peak_dbfs<=-30:parser.error('peak must be -90..-30 dBFS')
        if args.corpus=='channels' and args.input_channels!=8:parser.error('Channel corpus requires 8 inputs')
        if any((ROOT/'captures'/f'{args.label}_{key}.wav').exists() for key in ('physical','virtual')):
            parser.error('Label already exists; use a new label to preserve evidence')
        render=next(d for d in devices if d['name']==args.render and not d['isLoopbackDevice'])
        targets=[d for d in devices if d['isLoopbackDevice'] and d['name'] in (
            args.render+' [Loopback]', 'Headphones (Razer Hammerhead V3) [Loopback]')]
        if len(targets)!=2 or render['maxOutputChannels']!=8:
            raise RuntimeError('Expected 8-channel Razer render and two loopbacks')
        source=np.zeros((48000*5,8),dtype=np.float32)
        rng=np.random.default_rng(1532058)
        # Independent L-only and R-only noise; 0.5 s guards. Peak <= -30 dBFS.
        for channel,start in ((0,24000),(1,132000)):
            source[start:start+72000,channel]=rng.uniform(-1,1,72000)*10**(-30/20)
        if args.corpus=='channels':
            source=np.zeros((48000*7,8),dtype=np.float32)
            for channel in range(8):
                start=24000+channel*36000
                source[start:start+24000,channel]=rng.uniform(-1,1,24000)*10**(-30/20)
        period_frames=len(source)
        source*=10**((args.peak_dbfs+30)/20)
        if args.corpus=='silence':source[:]=0
        if args.input_channels==2:source=source[:,:2].copy()
        source=np.tile(source,(args.repeats,1))
        suffix=('_channels' if args.corpus=='channels' else '')+('' if args.repeats==1 else f'_repeat{args.repeats}')
        if args.input_channels==2:suffix+='_stereo'
        if args.corpus=='silence':suffix+='_silence'
        if args.peak_dbfs!=-30:suffix+=f'_level{args.peak_dbfs:g}'
        source_path=ROOT/f'probes/route_lr_seed1532058{suffix}.wav'
        source_mask=3 if args.input_channels==2 else 0x63f
        wav(source_path,source,source_mask)
        write_json(ROOT/('probes/manifest'+suffix+'.json'),{'id':'route_lr_seed1532058'+suffix,'seed':1532058,
            'repeats':args.repeats,'period_frames':period_frames,
            'sha256':sha(source_path),'rate':48000,'format':'float32','mask':hex(source_mask),
            'channel_order':['FL','FR','FC','LFE','BL','BR','SL','SR'][:args.input_channels],
            'purpose':'Preliminary route gate only; not the full spec corpus','peak_dbfs':args.peak_dbfs})
        from inspect_environment import endpoint_snapshot
        before=endpoint_snapshot()
        streams=[];records={};out=None
        try:
            for d in targets:
                key='virtual' if d['name']==args.render+' [Loopback]' else 'physical'
                records[key]={'device':d,'chunks':[],'statuses':[],'callbacks':[]}
                def callback(data,frames,timing,status,key=key):
                    record=records[key]
                    record['chunks'].append(data)
                    record['callbacks'].append({'frames':frames,'timing':timing})
                    if status:record['statuses'].append(status)
                    return None,pa.paContinue
                streams.append(audio.open(format=pa.paFloat32,channels=d['maxInputChannels'],
                    rate=48000,input=True,input_device_index=d['index'],
                    frames_per_buffer=480,stream_callback=callback))
            out=audio.open(format=pa.paFloat32,channels=args.input_channels,rate=48000,output=True,
                output_device_index=render['index'],frames_per_buffer=480)
            time.sleep(.3)
            playback_start_utc=datetime.datetime.now(datetime.timezone.utc).isoformat()
            for block in range(0,len(source),480):out.write(source[block:block+480].tobytes())
            time.sleep(.5)
        finally:
            if out:out.stop_stream();out.close()
            for stream in streams:stream.stop_stream();stream.close()
        after=endpoint_snapshot()
        for key,record in records.items():
            data=np.frombuffer(b''.join(record.pop('chunks')),dtype='<f4').reshape(-1,record['device']['maxInputChannels'])
            path=ROOT/'captures'/f'{args.label}_{key}.wav'
            wav(path,data,0x63f if key=='virtual' else 3)
            record.update({'utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),
                'source_sha256':sha(source_path),'sha256':sha(path),'frames':len(data),
                'rate':48000,'format':'float32','channel_mask':'0x63f' if key=='virtual' else '0x3',
                'clipping_samples':int(np.count_nonzero(np.abs(data)>=1)),
                'peak':float(np.max(np.abs(data))) if len(data) else None,
                'state_label':args.label,'render':render,'tools':{k:inventory[k] for k in ('python','pyaudiowpatch','numpy','portaudio')},
                'source_file':source_path.name,'repeats':args.repeats,
                'playback_start_utc':playback_start_utc,
                'corpus':args.corpus,'period_frames':period_frames,
                'requested_input_channels':args.input_channels,'source_channel_mask':hex(source_mask),
                'endpoints_before':before,'endpoints_after':after,
                'warning':'Not yet qualified post-DSP; no microphone capture; volume and effects require environment record'})
            write_json(path.with_suffix('.json'),record)
            print(key,record['frames'],record['peak'],record['statuses'])

if __name__=='__main__':main()
