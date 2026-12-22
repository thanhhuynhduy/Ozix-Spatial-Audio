#!/usr/bin/env python3
"""Build .deb and .rpm packages for Ozix Spatial Audio with desktop & tray icons."""
import json
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PKG_NAME = 'ozix-spatial-audio'
VERSION = '1.0.0'
RELEASE = '1'
ARCH_DEB = 'amd64'
ARCH_RPM = 'x86_64'
ICON_SIZES = (16, 20, 22, 24, 32, 40, 48, 64, 96, 128, 256, 512)
DIST = ROOT / 'dist'

DESKTOP_ENTRY = """[Desktop Entry]
Type=Application
Name=Ozix Spatial Audio
GenericName=Spatial Audio & Equalizer
Comment=7.1 virtual surround, measured THX enhancements, and 10-band EQ for PipeWire
Exec=/usr/bin/ozix-spatial-audio
Icon=ozix-spatial-audio
Terminal=false
Categories=AudioVideo;Audio;Mixer;
Keywords=spatial;audio;thx;razer;eq;equalizer;pipewire;7.1;
StartupWMClass=ozix-spatial-audio
StartupNotify=true
"""

LAUNCHER_SCRIPT = """#!/usr/bin/env bash
set -euo pipefail
APP_DIR="/opt/ozix-spatial-audio"
USER_VENV="${XDG_DATA_HOME:-$HOME/.local/share}/ozix-spatial-audio/venv"

PYTHON=""
for candidate in "$APP_DIR/.venv/bin/python" "$USER_VENV/bin/python" "python3"; do
    if command -v "$candidate" >/dev/null 2>&1 || [ -x "$candidate" ]; then
        if "$candidate" -c "import PySide6.QtWidgets" >/dev/null 2>&1; then
            PYTHON="$candidate"
            break
        fi
    fi
done

if [ -z "$PYTHON" ]; then
    echo "Ozix Spatial Audio: PySide6 not found. Installing into $USER_VENV..." >&2
    mkdir -p "$(dirname "$USER_VENV")"
    python3 -m venv "$USER_VENV"
    "$USER_VENV/bin/pip" install --upgrade pip -q
    "$USER_VENV/bin/pip" install PySide6-Essentials -q
    PYTHON="$USER_VENV/bin/python"
fi

exec "$PYTHON" -B "$APP_DIR/run.py" "$@"
"""

SERVICE_UNIT = """[Unit]
Description=Ozix Spatial Audio
After=pipewire.service pipewire-pulse.service wireplumber.service
Wants=pipewire.service pipewire-pulse.service wireplumber.service

[Service]
Type=simple
WorkingDirectory=/opt/ozix-spatial-audio
ExecStart=/usr/bin/python3 -B /opt/ozix-spatial-audio/teknik/Listen.py --settings %h/.config/blackshark-spatial/settings-v4.json --request %h/.config/blackshark-spatial/request.json --state %h/.config/blackshark-spatial/state.json
Restart=on-failure
RestartSec=3

[Install]
WantedBy=default.target
"""

POSTINST_SCRIPT = """#!/bin/sh
set -e
if command -v gtk-update-icon-cache >/dev/null 2>&1; then
    gtk-update-icon-cache -f -t /usr/share/icons/hicolor >/dev/null 2>&1 || true
fi
if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database -q /usr/share/applications >/dev/null 2>&1 || true
fi
if command -v systemctl >/dev/null 2>&1; then
    systemctl --global enable ozix-spatial-audio.service >/dev/null 2>&1 || true
fi
exit 0
"""

PRERM_SCRIPT = """#!/bin/sh
set -e
exit 0
"""

DEB_CONTROL = f"""Package: {PKG_NAME}
Version: {VERSION}
Section: sound
Priority: optional
Architecture: {ARCH_DEB}
Depends: python3 (>= 3.11), python3-venv, pipewire, pipewire-pulse | pulseaudio-utils, libc6
Recommends: python3-pip, alsa-utils
Maintainer: Ozix Spatial Audio Fork <noreply@localhost>
Homepage: https://github.com/Phalcon132/Ozix-Spatial-Audio
Description: Spatial headphone audio and 10-band EQ for Linux (PipeWire)
 Ozix exposes a virtual 7.1 PipeWire sink and renders it to stereo headphones
 using a measured THX Hammerhead V3 8-channel FIR model, live bypass,
 measured THX 2.0.1.21 enhancement curves, 10-band peaking EQ, per-channel
 calibration, and linked stereo C limiters.
 Originally created by Phalcon132.
"""


def run(*args, cwd=None):
    return subprocess.run(args, cwd=cwd, check=True, capture_output=True, text=True)


def write_exec(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding='utf-8', newline='\n')
    path.chmod(0o755)


def write_text(path, content, mode=0o644):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding='utf-8', newline='\n')
    path.chmod(mode)


def populate_fs_root(dest):
    app_dir = dest / 'opt' / PKG_NAME
    app_dir.mkdir(parents=True, exist_ok=True)
    manifest = json.loads((ROOT / 'MANIFEST.json').read_text(encoding='utf-8'))
    for rel in [*manifest['files'], 'MANIFEST.json']:
        src = ROOT / rel
        if src.is_symlink() or not src.is_file():
            raise RuntimeError(f'Invalid runtime file: {rel}')
        target = app_dir / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, target)
        target.chmod(0o755 if src.suffix == '.so' or os.access(src, os.X_OK) else 0o644)
    # Copy docs summary & credits
    for doc in ('README.md', 'THIRD_PARTY.md'):
        if (ROOT / doc).is_file():
            dst = app_dir / doc
            shutil.copy2(ROOT / doc, dst)
            dst.chmod(0o644)
    # Launcher
    write_exec(dest / 'usr/bin' / PKG_NAME, LAUNCHER_SCRIPT)
    # Desktop entry
    write_text(dest / 'usr/share/applications' / f'{PKG_NAME}.desktop', DESKTOP_ENTRY)
    # Icons (taskbar + tray + app switcher)
    for size in ICON_SIZES:
        src = ROOT / 'teknik/icons' / f'{size}.png'
        dst = dest / f'usr/share/icons/hicolor/{size}x{size}/apps' / f'{PKG_NAME}.png'
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        dst.chmod(0o644)
    svg_dst = dest / 'usr/share/icons/hicolor/scalable/apps' / f'{PKG_NAME}.svg'
    svg_dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(ROOT / 'teknik/ozix-spatial-audio.svg', svg_dst)
    svg_dst.chmod(0o644)
    # Systemd user service template
    write_text(dest / 'usr/lib/systemd/user' / f'{PKG_NAME}.service', SERVICE_UNIT)
    # Ensure sessions directory exists and is writable by desktop users running from /opt
    sess_dir = app_dir / 'teknik/sessions'
    sess_dir.mkdir(parents=True, exist_ok=True)
    sess_dir.chmod(0o1777)


def build_deb(stage):
    deb_root = stage / 'deb'
    populate_fs_root(deb_root)
    debian = deb_root / 'DEBIAN'
    debian.mkdir(parents=True, exist_ok=True)
    write_text(debian / 'control', DEB_CONTROL)
    write_exec(debian / 'postinst', POSTINST_SCRIPT)
    write_exec(debian / 'prerm', PRERM_SCRIPT)
    out = DIST / f'{PKG_NAME}_{VERSION}_{ARCH_DEB}.deb'
    run('dpkg-deb', '--build', '--root-owner-group', str(deb_root), str(out))
    return out


def build_rpm(stage):
    rpm_top = stage / 'rpmbuild'
    for sub in ('BUILD', 'RPMS', 'SOURCES', 'SPECS', 'SRPMS'):
        (rpm_top / sub).mkdir(parents=True, exist_ok=True)
    payload_root = stage / 'rpm-payload'
    prefix = payload_root / f'{PKG_NAME}-{VERSION}'
    populate_fs_root(prefix)
    tarball = rpm_top / 'SOURCES' / f'{PKG_NAME}-{VERSION}.tar.gz'
    with tarfile.open(tarball, 'w:gz') as tf:
        tf.add(prefix, arcname=f'{PKG_NAME}-{VERSION}')
    spec = f"""%global debug_package %{{nil}}
%global _enable_debug_packages 0
%global __os_install_post %{{nil}}
Name:           {PKG_NAME}
Version:        {VERSION}
Release:        {RELEASE}%{{?dist}}
Summary:        Spatial headphone audio and 10-band EQ for Linux (PipeWire)
License:        Unspecified
URL:            https://github.com/Phalcon132/Ozix-Spatial-Audio
Source0:        {PKG_NAME}-{VERSION}.tar.gz
BuildArch:      {ARCH_RPM}
AutoReqProv:    no
Requires:       python3 >= 3.11, pipewire

%description
Ozix exposes a virtual 7.1 PipeWire sink and renders it to stereo headphones
using a measured THX Hammerhead V3 8-channel FIR model, live bypass,
measured THX 2.0.1.21 enhancement curves, 10-band peaking EQ, per-channel
calibration, and linked stereo C limiters.
Originally created by Phalcon132.

%prep
%setup -q

%build

%install
rm -rf %{{buildroot}}
mkdir -p %{{buildroot}}
cp -a opt usr %{{buildroot}}/
chmod 1777 %{{buildroot}}/opt/{PKG_NAME}/teknik/sessions

%post
if command -v gtk-update-icon-cache >/dev/null 2>&1; then
    gtk-update-icon-cache -f -t /usr/share/icons/hicolor >/dev/null 2>&1 || true
fi
if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database -q /usr/share/applications >/dev/null 2>&1 || true
fi

%postun
if command -v gtk-update-icon-cache >/dev/null 2>&1; then
    gtk-update-icon-cache -f -t /usr/share/icons/hicolor >/dev/null 2>&1 || true
fi
if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database -q /usr/share/applications >/dev/null 2>&1 || true
fi

%files
/opt/{PKG_NAME}
/usr/bin/{PKG_NAME}
/usr/share/applications/{PKG_NAME}.desktop
/usr/share/icons/hicolor/*/apps/{PKG_NAME}.png
/usr/share/icons/hicolor/scalable/apps/{PKG_NAME}.svg
/usr/lib/systemd/user/{PKG_NAME}.service
"""
    spec_path = rpm_top / 'SPECS' / f'{PKG_NAME}.spec'
    write_text(spec_path, spec)
    run('rpmbuild', '--define', f'_topdir {rpm_top}', '-bb', str(spec_path))
    built = list((rpm_top / 'RPMS' / ARCH_RPM).glob('*.rpm'))
    if not built:
        raise RuntimeError('No RPM file produced')
    out = DIST / built[0].name
    shutil.copy2(built[0], out)
    return out


def main():
    print('Rebuilding native plugins and manifests...')
    run(sys.executable, '-B', str(ROOT / 'build.py'))
    DIST.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='ozix-pkg-') as tmp:
        stage = Path(tmp)
        deb = build_deb(stage)
        print('Built DEB:', deb)
        if shutil.which('rpmbuild'):
            rpm = build_rpm(stage)
            print('Built RPM:', rpm)
        else:
            print('Skipped RPM: rpmbuild not found')


if __name__ == '__main__':
    main()
