#!/usr/bin/env python3
"""Configure the current user's explicit PCI stereo output for Ozix."""
import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from install import atomic_text, quoted


def run(*args):
    return subprocess.run(args, check=True, capture_output=True, text=True).stdout


def main():
    parser = argparse.ArgumentParser(description='Set up Ozix for an analog 3.5 mm headset')
    parser.add_argument('--sink', help='Exact physical stereo sink name from pactl list short sinks')
    args = parser.parse_args()
    sinks = json.loads(run('pactl', '-f', 'json', 'list', 'sinks'))
    if not args.sink:
        for sink in sinks:
            if sink.get('name', '').startswith('alsa_output.') and sink.get('properties', {}).get('device.bus') == 'pci':
                print(sink['name'], sink.get('description', ''), sink.get('channel_map', ''))
        parser.error('Choose the physical output above with --sink NAME')
    matches = [sink for sink in sinks if sink.get('name') == args.sink]
    if len(matches) != 1 or not args.sink.startswith('alsa_output.') or matches[0].get('properties', {}).get('device.bus') != 'pci' or matches[0].get('channel_map') != 'front-left,front-right':
        parser.error('The selected sink must be a present PCI analog stereo output')
    active = matches[0].get('active_port')
    print('Physical output:', args.sink, '| active port:', active)
    print('A 3.5 mm headset cannot identify itself to Linux; confirm this port feeds the headset.')
    run(sys.executable, '-B', str(ROOT / 'build.py'))
    if any(character.isspace() for character in str(ROOT)):
        parser.error('Move the source to a path without spaces before installing the service')
    unit = Path.home() / '.config/systemd/user/ozix-spatial-audio.service'
    content = ('[Unit]\nDescription=Ozix Spatial Audio for analog headphones\n'
               'After=pipewire.service pipewire-pulse.service wireplumber.service\n'
               'Wants=pipewire.service pipewire-pulse.service wireplumber.service\n\n'
               '[Service]\nType=simple\nWorkingDirectory=' + str(ROOT) + '\n'
               'Environment=' + quoted('OZIX_ANALOG_SINK=' + args.sink) + '\n'
               'ExecStart=' + quoted(sys.executable) + ' -B ' + quoted(ROOT / 'teknik/Listen.py') + '\n'
               'Restart=on-failure\nRestartSec=3\n\n[Install]\nWantedBy=default.target\n')
    atomic_text(unit, content)
    run('systemctl', '--user', 'daemon-reload')
    run('systemctl', '--user', 'enable', 'ozix-spatial-audio.service')
    run('systemctl', '--user', 'restart', 'ozix-spatial-audio.service')
    for _ in range(30):
        names = {sink['name'] for sink in json.loads(run('pactl', '-f', 'json', 'list', 'sinks'))}
        if 'blackshark.spatial.app' in names:
            run('pactl', 'set-default-sink', 'blackshark.spatial.app')
            print('Ozix is running and is the default output.')
            return
        time.sleep(.5)
    raise RuntimeError('Ozix did not become ready; check journalctl --user -u ozix-spatial-audio.service')


if __name__ == '__main__':
    try: main()
    except (OSError, subprocess.CalledProcessError, RuntimeError) as error:
        print('Setup failed:', error, file=sys.stderr)
        raise SystemExit(1)
