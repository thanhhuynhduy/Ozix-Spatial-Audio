"""Reconnect only the PID/serial-verified filter output to the same headset."""
import time
import Device,EQControl
from Graph import SINK,OUTPUT

# PipeWire 1.4.2 move-stream writes target.object metadata. Writing that key
# directly also preserves an explicit target when it happens to be the default.
# node.dont-move=False / dont-fallback=True / linger=True are required in Graph.

def props(node):return node.get('info',{}).get('props',{})

def owned_output(native,data,pid,target,identity=None):
    virtual=EQControl.owned_node(native,SINK,pid)
    vp=props(virtual)
    outputs=[n for n in native if n.get('type')=='PipeWire:Interface:Node' and props(n).get('node.name')==OUTPUT]
    if len(outputs)!=1:raise RuntimeError('The Ozix output node is ambiguous or not ready.')
    node=outputs[0];p=props(node)
    if p.get('client.id')!=vp.get('client.id') or p.get('media.class')!='Stream/Output/Audio':
        raise RuntimeError('Could not verify the output owner. The route was not changed.')
    if p.get('object.serial') is None:raise RuntimeError('Could not read the Ozix output identity.')
    if str(p.get('application.process.id',pid))!=str(pid):raise RuntimeError('Ozix output process identity mismatch.')
    current=(virtual['id'],str(vp['object.serial']),node['id'],str(p['object.serial']))
    if identity is not None and current!=identity:raise RuntimeError('The Ozix connection changed. The stale route was not applied.')
    rows=[f for f in data['sink-inputs'] if f.get('properties',{}).get('node.name')==OUTPUT]
    if len(rows)!=1 or str(rows[0].get('properties',{}).get('object.serial'))!=str(p['object.serial']):
        raise RuntimeError('Could not match the output stream to its native node.')
    sinks=[n for n in native if n.get('type')=='PipeWire:Interface:Node' and props(n).get('node.name')==target['name']]
    if len(sinks)!=1 or props(sinks[0]).get('media.class')!='Audio/Sink':raise RuntimeError('The new physical output is not ready yet.')
    physical=sinks[0];serial=props(physical).get('object.serial')
    if serial is None or str(serial)!=str(target.get('properties',{}).get('object.serial')):
        raise RuntimeError('The new output identity changed. The route was not changed.')
    return node,physical,current

def linked(native,output,target):
    ports={n['id']:n for n in native if n.get('type')=='PipeWire:Interface:Port'}
    channels=set()
    for n in native:
        if n.get('type')!='PipeWire:Interface:Link':continue
        info=n.get('info',{})
        if info.get('output-node-id')!=output['id']:continue
        if info.get('input-node-id')!=target['id']:return False
        if info.get('state') not in {'active','paused'}:return False
        out=ports.get(info.get('output-port-id'),{});dest=ports.get(info.get('input-port-id'),{})
        channel=props(out).get('audio.channel')
        if channel not in {'FL','FR'} or channel!=props(dest).get('audio.channel'):return False
        channels.add(channel)
    return channels=={'FL','FR'}

def follow(data,current,process,report,save,check_routes,stamp,timeout=12):
    try:selected=Device.physical(data,current=current)
    except Device.SelectionError as error:
        if error.code!='missing':raise
        selected=None
    if selected is not None and Device.incarnation(selected)==Device.incarnation(current):
        return data,current,check_routes(data,current['name'])
    report.update(status='reconnecting',stage='output_reconnect',connection_message='Headset connection changed. Waiting for the output…')
    save();print(report['connection_message'],flush=True)
    deadline=time.monotonic()+timeout;sent=set();identity=None;last_error=None
    while True:
        if time.monotonic()>=deadline:
            raise RuntimeError('The headset did not reconnect in time. Check the connection and press Start. Details • '+str(last_error))
        if process.poll() is not None:raise RuntimeError('The Ozix audio engine stopped during reconnection.')
        try:
            data=Device.snapshot();selected=Device.physical(data,current=current)
            if not selected.get('volume') or any(not 0<=v.get('value',-1)<=65536 for v in selected['volume'].values()):
                raise RuntimeError('The new physical output is above 100% or its level cannot be read.')
            native=EQControl.snapshot()
            output,physical,observed=owned_output(native,data,process.pid,selected,identity)
            identity=observed
            key=(observed,Device.incarnation(selected))
            if key not in sent:
                # Freshly resolve both endpoint serials immediately before the write.
                fresh=Device.snapshot();choice=Device.physical(fresh,current=current)
                if Device.incarnation(choice)!=Device.incarnation(selected):continue
                newer=EQControl.snapshot()
                output,physical,_=owned_output(newer,fresh,process.pid,choice,identity)
                Device.run(['pw-metadata','-n','default',str(output['id']),'target.object',str(props(physical)['object.serial']),'Spa:Id'])
                sent.add(key)
                # Do not trust an acknowledgement as proof of an actual link.
                data=Device.snapshot();selected=Device.physical(data,current=current)
                native=EQControl.snapshot();output,physical,_=owned_output(native,data,process.pid,selected,identity)
                if key!=(identity,Device.incarnation(selected)):continue
            route=check_routes(data,selected['name'])
            if not linked(native,output,physical):raise RuntimeError("Waiting for the new output's left and right connections.")
            event={'time':stamp(),'from':current['name'],'to':selected['name'],
                   'from_identity':list(Device.incarnation(current)),'to_identity':list(Device.incarnation(selected)),
                   'mode':Device.mode(selected),'same_headset_serial':Device.headset_serial(selected),
                   'owned_output_id':output['id'],'owned_output_serial':props(output)['object.serial'],
                   'physical_volume':selected['volume'],'stereo_links_verified':True,
                   'default_or_volume_written':False}
            report.setdefault('output_transitions',[]).append(event)
            report.update(physical_target=selected['name'],physical_mode=event['mode'],status='ready',stage='listening',connection_message=None)
            report['last_snapshot']=data;save()
            print('Ozix output reconnected: '+{'wired':'USB wired','wireless':'wireless','analog':'analog'}.get(event['mode'],event['mode']),flush=True)
            return data,selected,route
        except Device.SelectionError as error:
            if error.code!='missing':raise
            last_error=error
        except RuntimeError as error:last_error=error
        report['reconnect_last_problem']=str(last_error);save()
        time.sleep(.3)
