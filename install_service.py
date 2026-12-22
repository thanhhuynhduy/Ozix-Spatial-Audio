#!/usr/bin/env python3
"""Install the headless Ozix engine independently of the source checkout."""
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

SOURCE = Path(__file__).resolve().parent
sys.path.insert(0, str(SOURCE))
from install import atomic_text, quoted
sys.path.insert(0, str(SOURCE / 'teknik'))
from LabAudio import integrity


def run(*args):
    return subprocess.run(args, check=True, capture_output=True, text=True).stdout


def main():
    run(sys.executable, '-B', str(SOURCE / 'build.py'))
    integrity(SOURCE)
    integrity(SOURCE / 'teknik')
    target = Path.home() / '.local/share/ozix-spatial-audio'
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.ozix-install-', dir=target.parent) as temporary:
        staged = Path(temporary) / 'app'
        staged.mkdir()
        manifest = json.loads((SOURCE / 'MANIFEST.json').read_text())
        for name in [*manifest['files'], 'MANIFEST.json']:
            source = SOURCE / name
            if source.is_symlink() or not source.is_file():
                raise RuntimeError('Invalid runtime file: ' + name)
            destination = staged / name
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, destination)
        integrity(staged)
        integrity(staged / 'teknik')
        previous = target.with_name(target.name + '.previous')
        if previous.exists():
            shutil.rmtree(previous)
        if target.exists():
            target.rename(previous)
        staged.rename(target)
    unit = Path.home() / '.config/systemd/user/ozix-spatial-audio.service'
    if any(character.isspace() for character in str(target)):
        raise RuntimeError('Installation path cannot contain spaces')
    sys.path.insert(0, str(target / 'teknik'))
    import UserEQ
    settings_file = UserEQ.config_path()
    request_file = settings_file.with_name('request.json')
    state_file = settings_file.with_name('state.json')
    content = ('[Unit]\nDescription=Ozix Spatial Audio\n'
               'After=pipewire.service pipewire-pulse.service wireplumber.service\n'
               'Wants=pipewire.service pipewire-pulse.service wireplumber.service\n\n'
               '[Service]\nType=simple\nWorkingDirectory=' + str(target) + '\n'
               'ExecStart=' + quoted(sys.executable) + ' -B ' + quoted(target / 'teknik/Listen.py')
               + ' --settings ' + quoted(settings_file)
               + ' --request ' + quoted(request_file)
               + ' --state ' + quoted(state_file) + '\n'
               'Restart=on-failure\nRestartSec=3\n\n[Install]\nWantedBy=default.target\n')
    atomic_text(unit, content)
    run('systemctl', '--user', 'daemon-reload')
    run('systemctl', '--user', 'enable', 'ozix-spatial-audio.service')
    run('systemctl', '--user', 'restart', 'ozix-spatial-audio.service')
    print('Installed Ozix engine:', target)
    print('Service:', unit)


if __name__ == '__main__':
    try: main()
    except (OSError, subprocess.CalledProcessError, RuntimeError, ValueError) as error:
        print('Install failed:', error, file=sys.stderr)
        raise SystemExit(1)
