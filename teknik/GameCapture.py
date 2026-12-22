"""Shared GW2 routing and waveform checks for retrospective capture."""
import array,math,sys
from LabAudio import wav_info
from Graph import SINK,OUTPUT,CHANNEL_MAP
from Listen import check_routes

def is_game(name):return 'guild wars 2' in str(name).casefold()

def game_routes(data,target,require_game=True,allow_foreign=False):
    route=check_routes(data,target)
    games=[a for a in route['applications'] if is_game(a['name'])]
    if not games and require_game:raise RuntimeError('GW2 audio stream not found on Ozix output. Launch the game and route it to Ozix first.')
    if any(a.get('channel_map')!=CHANNEL_MAP for a in games):
        raise RuntimeError('GW2 is not outputting a 7.1 stream in this session. 8-channel capture was not started.')
    foreign=[a for a in route['applications'] if not is_game(a['name']) and not a.get('corked',True) and not a.get('mute',False)]
    if foreign and not allow_foreign:raise RuntimeError('Pause other audio streams first: '+', '.join(a['name'] for a in foreign))
    return games

def foreign_audio(data,target=None):
    sinks=[s for s in data['sinks'] if s['name']==SINK]
    if len(sinks)!=1:return []
    result=[]
    for row in data['sink-inputs']:
        targets={sinks[0]['index']}|{s['index'] for s in data['sinks'] if s['name']==target}
        if row['sink'] not in targets or row.get('corked',True) or row.get('mute',False):continue
        props=row.get('properties',{});name=props.get('application.name',props.get('node.name','unknown'))
        if props.get('node.name')==OUTPUT or (is_game(name) and row['sink']==sinks[0]['index']):continue
        role=props.get('media.role')
        result.append({'name':name,'index':row['index'],'media_role':role,
                       'destination':'virtual-input' if row['sink']==sinks[0]['index'] else 'physical-output-bypass',
                       'possible_event_sound':role=='event' or 'canberra' in str(name).casefold()})
    return result

def volumes(data,target):
    return sorted([{'name':s['name'],'mute':s.get('mute',False),
                    'raw':{k:v['value'] for k,v in s['volume'].items()}}
                   for s in data['sinks'] if s['name'] in {SINK,target}],key=lambda s:s['name'])

def waveform_stats(path):
    fmt,(offset,size)=wav_info(path);channels=fmt['channels'];energy=[0.]*channels;peak=[0.]*channels;nonzero=[0]*channels
    with path.open('rb') as f:
        f.seek(offset);remaining=size
        while remaining:
            raw=f.read(min(48000*channels*4,remaining))
            if not raw:raise RuntimeError('Audio file is missing.')
            values=array.array('f');values.frombytes(raw)
            if sys.byteorder!='little':values.byteswap()
            for ch in range(channels):
                plane=values[ch::channels]
                if not plane:continue
                energy[ch]+=sum(v*v for v in plane)
                peak[ch]=max(peak[ch],abs(min(plane)),abs(max(plane)))
                nonzero[ch]+=sum(v!=0 for v in plane)
            remaining-=len(raw)
    if not all(math.isfinite(v) for v in energy+peak):raise RuntimeError('Audio recording contains invalid float values.')
    frames=size//(channels*4)
    return {'peak_per_channel':peak,'rms_per_channel':[math.sqrt(v/max(1,frames)) for v in energy],
            'nonzero_samples_per_channel':nonzero,'finite':True}

if __name__=='__main__':
    print('Use the Watch game button in the Ozix window.')
