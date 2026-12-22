"""Read-only Windows reference inventory; omit USB serials and account data."""
from route_probe import ROOT, write_json
import datetime, platform, struct, winreg, warnings
warnings.filterwarnings('ignore', category=UserWarning)
from pycaw.pycaw import AudioUtilities

def endpoint_snapshot():
    rows=[]
    for device in AudioUtilities.GetAllDevices(data_flow=0,device_state=1):
        if not any(x in (device.FriendlyName or '') for x in ('Razer','7.1 Surround','THX Spatial')):continue
        v=device.EndpointVolume
        row={'name':device.FriendlyName,'id':device.id,'volume_scalar':v.GetMasterVolumeLevelScalar(),
             'volume_db':v.GetMasterVolumeLevel(),'mute':bool(v.GetMute())}
        endpoint=device.id.split('.')[-1]
        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                'SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\MMDevices\\Audio\\Render\\'+endpoint+'\\Properties') as key:
                raw=winreg.QueryValueEx(key,'{f19f064d-082c-4e27-bc73-6882a1bb8e4c},0')[0]
            # Serialized property blob has an 8-byte header before WAVEFORMATEX.
            tag,ch,rate,avg,align,bits=struct.unpack_from('<HHIIHH',raw,8)
            row['registry_endpoint_format']={'rate':rate,'channels':ch,'bits':bits,
                'channel_mask':hex(struct.unpack_from('<I',raw,28)[0]),
                'subformat_tag':struct.unpack_from('<I',raw,32)[0],
                'note':'Registry shared format; capture client uses float32 conversion'}
        except OSError as e:row['format_error']=str(e)
        rows.append(row)
    return rows

def main():
    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,'SOFTWARE\\Microsoft\\Windows NT\\CurrentVersion') as key:
        get=lambda name:winreg.QueryValueEx(key,name)[0]
        build=get('CurrentBuild')+'.'+str(get('UBR'));release=get('DisplayVersion')
    environment={'utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),
        'windows_build':build,'windows_release':release,'windows_edition':'Windows 11 Pro',
        'architecture':platform.machine(),'razer_app_name':'7.1 Surround Sound',
        'razer_app_version':'1.0.1.21 (installed product registry)',
        'license_or_trial_state':'Surround toggle usable; license/trial expiry not verified. UI advertises upgrade to THX Spatial Audio.',
        'headset_model':'Razer Hammerhead V3 Wired Earbuds','usb_vid_pid':'1532:058C',
        'dac_firmware':None,'usb_connection':{'type':'USB-A male to USB-C female adapter',
            'source':'user confirmed','brand_model':None,'hub_chain':'not verified'},
        'render_endpoint':'Speakers (7.1 Surround Sound)',
        'capture_endpoint':'Headphones (Razer Hammerhead V3) [WASAPI loopback]',
        'endpoints_after_route_test':endpoint_snapshot(),
        'razer_mode':'ENABLE SURROUND SOUND on at start and restored on at end',
        'eq':'No EQ exposed on inspected 7.1 Surround Sound main page',
        'virtual_speakers':'No calibration controls exposed on inspected main page',
        'mic_controls':'Not measured; no microphone stream opened',
        'system_volume':'See endpoint snapshots; captured after initial six runs, not historical proof',
        'app_volume':'No application volume setting changed; exact per-run session level not recorded',
        'razer_volume':'No separate volume exposed on inspected main page',
        'driver_and_capture_tools':{'7.1 Surround Sound driver':'4.10.42.816, provider Razer',
            'Razer device setup wizard':'2.3.0.809 (not DAC firmware)',
            'python':platform.python_version(),'PyAudioWPatch':'0.2.12.9','numpy':'2.5.5','pycaw':'20260927',
            'comtypes':'1.5.0','PortAudio':'19.7.0-devel'},
        'unverified':['THX/Synapse installation not found in inspected app/uninstall inventories; not a disk-wide absence proof',
            'Windows enhancements, communications ducking, per-app volume and APO chain not fully inspected',
            'Actual input channel mask at driver boundary not independently confirmed',
            'DAC firmware and adapter brand/model unavailable'],
        'capture_route_status':'Physical loopback responds to surround on/off/on; virtual loopback is digital zero. Static FIR fitting blocked pending repeatability investigation.'}
    write_json(ROOT/'environment.json',environment)
    print(__import__('json').dumps(environment,indent=2))

if __name__=='__main__':main()
