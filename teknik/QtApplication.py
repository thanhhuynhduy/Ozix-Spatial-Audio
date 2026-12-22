"""Qt settings window with AUDIO, EQ, and CALIBRATION tabs backed by real PipeWire DSP."""
from pathlib import Path
import argparse
import copy
import shutil
import signal
import subprocess
import sys
import time

from PySide6.QtCore import Qt, QTimer, QRectF, QSignalBlocker
from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPalette
from PySide6.QtWidgets import (
    QApplication, QWidget, QFrame, QVBoxLayout, QHBoxLayout, QGridLayout,
    QLabel, QPushButton, QComboBox, QSlider, QAbstractButton, QSizePolicy,
    QTabWidget, QMessageBox, QInputDialog, QScrollArea,
)

import UserEQ
import MusicEQ
from CalibrationGraph import PROFILES, DEFAULT_PROFILE
from Application import Application as Controller
from LabAudio import ROOT, integrity
from Locale import LANGUAGES

BG = '#101419'
PANEL = '#191f27'
PANEL_ALT = '#141920'
BORDER = '#28323e'
TEXT = '#f1f5f8'
MUTED = '#8d9ba9'
GREEN = '#a4e681'
AMBER = '#f2c166'
RED = '#f27c7c'

SERVICE_NAME = 'ozix-spatial-audio.service'


def _service_unit_path():
    return Path.home() / '.config/systemd/user' / SERVICE_NAME


def _service_supported():
    return sys.platform == 'linux' and shutil.which('systemctl') is not None


def _system_service_unit_path():
    return Path('/usr/lib/systemd/user') / SERVICE_NAME


def _service_status():
    if not _service_supported():
        return {'supported': False, 'installed': False, 'enabled': False, 'active': False}
    installed = _service_unit_path().exists() or _system_service_unit_path().exists()
    enabled = False
    active = False
    if installed:
        enabled = subprocess.run(
            ['systemctl', '--user', 'is-enabled', SERVICE_NAME],
            capture_output=True, text=True,
        ).returncode == 0
        active = subprocess.run(
            ['systemctl', '--user', 'is-active', SERVICE_NAME],
            capture_output=True, text=True,
        ).returncode == 0
    return {'supported': True, 'installed': installed, 'enabled': enabled, 'active': active}


def _set_service_enabled(enable):
    if not _service_supported():
        raise RuntimeError('Systemd user service is only supported on Linux.')
    target = Path.home() / '.local/share/ozix-spatial-audio'
    install_script = ROOT.parent / 'install_service.py'
    system_unit = _system_service_unit_path()
    user_unit = _service_unit_path()
    if enable:
        if user_unit.exists() and (target / 'teknik/Listen.py').exists():
            subprocess.run(['systemctl', '--user', 'enable', SERVICE_NAME], check=True)
            subprocess.run(['systemctl', '--user', 'restart', SERVICE_NAME], check=True)
        elif system_unit.exists():
            subprocess.run(['systemctl', '--user', 'daemon-reload'], check=True)
            subprocess.run(['systemctl', '--user', 'enable', SERVICE_NAME], check=True)
            subprocess.run(['systemctl', '--user', 'restart', SERVICE_NAME], check=True)
        else:
            if not install_script.exists():
                raise RuntimeError('Service unit not found. Reinstall the package or run install_service.py from source.')
            subprocess.run([sys.executable, '-B', str(install_script)], check=True)
    else:
        if user_unit.exists() or system_unit.exists():
            subprocess.run(['systemctl', '--user', 'disable', '--now', SERVICE_NAME], check=False)
    return _service_status()


def _style_combo_popup(combo):
    view = combo.view()
    view.setFrameShape(QFrame.Shape.NoFrame)
    pal = view.palette()
    pal.setColor(QPalette.ColorRole.Base, QColor('#141a21'))
    pal.setColor(QPalette.ColorRole.Window, QColor('#141a21'))
    pal.setColor(QPalette.ColorRole.Text, QColor(TEXT))
    pal.setColor(QPalette.ColorRole.Highlight, QColor('#243822'))
    pal.setColor(QPalette.ColorRole.HighlightedText, QColor(GREEN))
    view.setPalette(pal)
    popup = view.parentWidget()
    if popup is not None:
        popup.setObjectName('comboPopup')
        popup.setPalette(pal)
        popup.setStyleSheet('QFrame#comboPopup { background: #141a21; border: 1px solid #354250; border-radius: 6px; padding: 2px; }')


def set_silently(widget, setter, value):
    blocker = QSignalBlocker(widget)
    setter(value)
    del blocker


class Slider(QSlider):
    """Custom styled slider supporting fractional steps (default half-dB) and zero marker."""

    def __init__(self, vertical=False, low=-12, high=12, step_scale=2, zero_mark=0, parent=None):
        super().__init__(Qt.Orientation.Vertical if vertical else Qt.Orientation.Horizontal, parent)
        self.step_scale = step_scale
        self.zero_mark = zero_mark
        self.setRange(int(round(low * step_scale)), int(round(high * step_scale)))
        self.setSingleStep(1)
        self.setPageStep(max(1, step_scale))
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        if vertical:
            self.setMinimumSize(36, 150)
            self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        else:
            self.setMinimumHeight(28)
        self.valueChanged.connect(self.update)

    def real_value(self):
        return self.value() / self.step_scale

    def set_real_value(self, value):
        set_silently(self, self.setValue, int(round(value * self.step_scale)))
        self.update()

    def coordinate(self, raw_value):
        span = max(1, self.maximum() - self.minimum())
        proportion = (raw_value - self.minimum()) / span
        if self.orientation() == Qt.Orientation.Vertical:
            return 10 + (1 - proportion) * (self.height() - 20)
        return 10 + proportion * (self.width() - 20)

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        vertical = self.orientation() == Qt.Orientation.Vertical
        where = self.coordinate(self.value())
        zero = self.coordinate(int(round(self.zero_mark * self.step_scale)))
        middle = self.width() / 2 if vertical else self.height() / 2

        # Base track
        p.setPen(QPen(QColor('#34404c'), 4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        if vertical:
            p.drawLine(int(middle), 10, int(middle), self.height() - 10)
        else:
            p.drawLine(10, int(middle), self.width() - 10, int(middle))

        # Active fill
        p.setPen(QPen(QColor(GREEN if self.isEnabled() else '#55616d'), 4,
                      Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        if vertical:
            p.drawLine(int(middle), int(zero), int(middle), int(where))
        else:
            origin = int(zero) if self.minimum() < 0 < self.maximum() else 10
            p.drawLine(origin, int(middle), int(where), int(middle))

        # Zero tick mark for bipolar sliders
        if vertical or (self.minimum() < 0 < self.maximum()):
            p.setPen(QPen(QColor('#64717e'), 1))
            if vertical:
                p.drawLine(int(middle) - 8, int(zero), int(middle) - 5, int(zero))
                p.drawLine(int(middle) + 5, int(zero), int(middle) + 8, int(zero))
            else:
                p.drawLine(int(zero), int(middle) - 8, int(zero), int(middle) - 5)
                p.drawLine(int(zero), int(middle) + 5, int(zero), int(middle) + 8)

        # Thumb
        cx, cy = (middle, where) if vertical else (where, middle)
        if self.hasFocus():
            p.setPen(QPen(QColor(GREEN), 1))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawEllipse(QRectF(cx - 9, cy - 9, 18, 18))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor('#d2f3bc' if self.isEnabled() else '#64717e'))
        p.drawEllipse(QRectF(cx - 6, cy - 6, 12, 12))

    def _from_event(self, event):
        if self.orientation() == Qt.Orientation.Vertical:
            proportion = 1 - (event.position().y() - 10) / max(1, self.height() - 20)
        else:
            proportion = (event.position().x() - 10) / max(1, self.width() - 20)
        self.setValue(round(self.minimum() + max(0, min(1, proportion)) * (self.maximum() - self.minimum())))

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.setFocus()
            self.setSliderDown(True)
            self._from_event(event)
            event.accept()
        else:
            super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self.isSliderDown():
            self._from_event(event)
            event.accept()
        else:
            super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        self.setSliderDown(False)
        super().mouseReleaseEvent(event)


class Switch(QAbstractButton):
    def __init__(self, checked=False, parent=None):
        super().__init__(parent)
        self.setCheckable(True)
        self.setChecked(checked)
        self.setFixedSize(40, 22)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.toggled.connect(self.update)

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        on = self.isChecked()
        enabled = self.isEnabled()
        track = GREEN if (on and enabled) else ('#5a7250' if on else '#3a4653')
        p.setBrush(QColor(track))
        p.drawRoundedRect(QRectF(1, 2, 38, 18), 9, 9)
        p.setBrush(QColor('#152310' if on else '#c3cdd5'))
        p.drawEllipse(QRectF(23 if on else 4, 5, 12, 12))
        if self.hasFocus():
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(QColor(GREEN), 1))
            p.drawRoundedRect(QRectF(0, 0, 39, 21), 10, 10)


class Card(QFrame):
    def __init__(self, title=None, subtitle=None, parent=None):
        super().__init__(parent)
        self.setObjectName('card')
        self.box = QVBoxLayout(self)
        self.box.setContentsMargins(16, 12, 16, 12)
        self.box.setSpacing(8)
        if title:
            t = QLabel(title)
            t.setObjectName('cardTitle')
            self.box.addWidget(t)
        if subtitle:
            s = QLabel(subtitle)
            s.setObjectName('muted')
            s.setWordWrap(True)
            self.box.addWidget(s)


class RootAdapter:
    def __init__(self, window):
        self.window = window

    def after(self, ms, fn):
        QTimer.singleShot(ms, self.window, fn)

    def withdraw(self):
        self.window.hide()

    def deiconify(self):
        self.window.showNormal()

    def lift(self):
        self.window.raise_()
        self.window.activateWindow()

    def quit(self):
        QApplication.instance().quit()


class StatusAdapter:
    def __init__(self, label):
        self.label = label
        self._text = ''

    def set(self, text):
        self._text = str(text)
        self.label.setText(self._text)

    def get(self):
        return self._text


class ButtonAdapter:
    def __init__(self, widget=None):
        self.widget = widget

    def configure(self, **kwargs):
        if self.widget and 'state' in kwargs:
            self.widget.setEnabled(kwargs['state'] != 'disabled')
        if self.widget and 'text' in kwargs:
            self.widget.setText(kwargs['text'])


class Dialogs:
    def __init__(self, window):
        self.window = window

    def showerror(self, title, message, **_kwargs):
        QMessageBox.warning(self.window, title, message)

    showwarning = showerror

    def askstring(self, title, message, **_kwargs):
        val, ok = QInputDialog.getText(self.window, title, message)
        return val if ok else None


class Window(QWidget, Controller):
    def __init__(self, settings_path, preview=False, start_hidden=False, instance=None, processing='classic', ir_profile=DEFAULT_PROFILE):
        self.processing_mode = processing
        self.ir_profile = ir_profile if ir_profile in PROFILES else DEFAULT_PROFILE
        QWidget.__init__(self)
        Controller.initialize(self, RootAdapter(self), settings_path, preview, start_hidden, instance)

        self.setObjectName('ozixWindow')
        self.setWindowTitle('Ozix Spatial Audio')
        self.resize(860, 860)
        self.setMinimumSize(780, 620)
        icon_file = ROOT / 'icons/128.png'
        if icon_file.exists():
            self.setWindowIcon(QIcon(str(icon_file)))
        self.messagebox = self.simpledialog = Dialogs(self)

        # Debounce live DSP saves/updates so dragging sliders is smooth and persists automatically.
        self._auto_apply_timer = QTimer(self)
        self._auto_apply_timer.setSingleShot(True)
        self._auto_apply_timer.setInterval(180)
        self._auto_apply_timer.timeout.connect(self._auto_apply)

        self._apply_style()
        self._build_ui()
        self.fill(self.document['current'])
        self._refresh_presets()
        self._refresh_headset_label()
        self._refresh_service_ui()
        self._update_engine_buttons()

        if self.settings_error:
            self.status.set(f'Settings warning (reset to default): {self.settings_error}')
        else:
            self.status.set(f'Ready · Persisted at {self.path}')

        if not self.preview:
            self.attach_tray()
            if not getattr(self, '_service_active', False) and not self.child:
                self.start()
            self.root.after(300, self.poll)

    def _apply_style(self):
        self.setStyleSheet(f'''
            QWidget#ozixWindow {{ background: {BG}; color: {TEXT}; }}
            QWidget {{ color: {TEXT}; font-family: "Inter", "Noto Sans", "Segoe UI", sans-serif; font-size: 13px; }}
            QLabel {{ background: transparent; }}
            QLabel#title {{ font-size: 18px; font-weight: 700; color: {TEXT}; }}
            QLabel#cardTitle {{ font-size: 14px; font-weight: 600; color: {TEXT}; }}
            QLabel#muted {{ font-size: 12px; color: {MUTED}; }}
            QLabel#valueLabel {{ font-family: "JetBrains Mono", "Consolas", monospace; font-size: 12px; color: {GREEN}; }}
            QLabel#statusBar {{ font-size: 12px; color: {MUTED}; padding: 4px 2px; }}
            QFrame#card {{
                background: {PANEL};
                border: 1px solid {BORDER};
                border-radius: 12px;
            }}
            QTabWidget::pane {{
                border: none;
                background: transparent;
                top: 6px;
            }}
            QTabBar::tab {{
                background: {PANEL_ALT};
                color: {MUTED};
                border: 1px solid {BORDER};
                border-radius: 8px;
                padding: 8px 22px;
                margin-right: 8px;
                font-weight: 600;
                letter-spacing: 0.6px;
            }}
            QTabBar::tab:selected {{
                background: #233022;
                color: {GREEN};
                border-color: #4f7740;
            }}
            QTabBar::tab:hover:!selected {{ color: {TEXT}; border-color: #3d4b5c; }}
            QPushButton {{
                background: #252e3a;
                color: {TEXT};
                border: 1px solid #354150;
                border-radius: 8px;
                padding: 7px 14px;
                font-weight: 600;
            }}
            QPushButton:hover:enabled {{ background: #2f3a48; }}
            QPushButton:disabled {{ color: #64717e; border-color: #252e3a; }}
            QPushButton#primary {{
                background: {GREEN};
                color: #12210d;
                border-color: {GREEN};
            }}
            QPushButton#primary:hover:enabled {{ background: #b8ee9b; }}
            QPushButton#primary:disabled {{ background: #3f5536; color: #1d2818; border-color: #3f5536; }}
            QPushButton#danger {{
                background: #332024;
                color: {RED};
                border-color: #5c323a;
            }}
            QComboBox {{
                background: #12171d;
                color: {TEXT};
                border: 1px solid {BORDER};
                border-radius: 8px;
                padding: 4px 28px 4px 12px;
                min-height: 22px;
            }}
            QComboBox:hover:enabled {{
                border-color: #4f7740;
            }}
            QComboBox:disabled {{
                color: {MUTED};
                background: #141920;
                border-color: #222b35;
            }}
            QComboBox::drop-down {{
                subcontrol-origin: padding;
                subcontrol-position: top right;
                width: 26px;
                border: none;
                background: transparent;
                border-top-right-radius: 8px;
                border-bottom-right-radius: 8px;
            }}
            QComboBox::down-arrow {{
                image: url({(ROOT / 'icons/chevron-down.svg').as_posix()});
                width: 12px;
                height: 12px;
            }}
            QComboBox::down-arrow:hover {{
                image: url({(ROOT / 'icons/chevron-down-hover.svg').as_posix()});
            }}
            QComboBox QAbstractItemView {{
                background-color: #141a21;
                color: {TEXT};
                border: none;
                padding: 2px;
                outline: 0;
                selection-background-color: #243822;
                selection-color: {GREEN};
            }}
            QComboBox QAbstractItemView::item {{
                padding: 8px 12px;
                min-height: 20px;
                color: {TEXT};
                background-color: #141a21;
            }}
            QComboBox QAbstractItemView::item:hover,
            QComboBox QAbstractItemView::item:selected {{
                background-color: #243822;
                color: {GREEN};
            }}
            QMessageBox, QInputDialog, QDialog {{
                background-color: {PANEL};
                color: {TEXT};
            }}
            QLineEdit {{
                background-color: #12171d;
                color: {TEXT};
                border: 1px solid {BORDER};
                border-radius: 6px;
                padding: 5px 8px;
            }}
        ''')

    def _build_ui(self):
        root_layout = QVBoxLayout(self)
        root_layout.setContentsMargins(18, 16, 18, 12)
        root_layout.setSpacing(12)

        # ---- Header ----
        header = QHBoxLayout()
        header.setSpacing(10)
        icon_label = QLabel()
        icon_file = ROOT / 'icons/48.png'
        if icon_file.exists():
            icon_label.setPixmap(QIcon(str(icon_file)).pixmap(34, 34))
        header.addWidget(icon_label)

        title_col = QVBoxLayout()
        title_col.setSpacing(1)
        t = QLabel('Ozix Spatial Audio')
        t.setObjectName('title')
        title_col.addWidget(t)
        self.headset_label = QLabel('Detecting audio output… · THX 8ch IR')
        self.headset_label.setObjectName('muted')
        title_col.addWidget(self.headset_label)
        header.addLayout(title_col, 1)

        self.start_btn = QPushButton('Start Engine')
        self.start_btn.setObjectName('primary')
        self.start_btn.clicked.connect(self.start)
        header.addWidget(self.start_btn)

        self.stop_btn = QPushButton('Stop')
        self.stop_btn.clicked.connect(self.stop)
        header.addWidget(self.stop_btn)

        self.apply_btn = QPushButton('Save && Apply')
        self.apply_btn.clicked.connect(self.apply)
        header.addWidget(self.apply_btn)

        root_layout.addLayout(header)

        # Adapters expected by Application.py controller
        self.start_button = ButtonAdapter(self.start_btn)
        self.stop_button = ButtonAdapter(self.stop_btn)
        self.game_button = ButtonAdapter(None)

        # ---- Tabs: AUDIO | EQ | CALIBRATION ----
        self.tabs = QTabWidget()
        self.tabs.addTab(self._build_audio_tab(), 'AUDIO')
        self.tabs.addTab(self._build_eq_tab(), 'EQ')
        self.tabs.addTab(self._build_calibration_tab(), 'CALIBRATION')
        root_layout.addWidget(self.tabs, 1)

        # ---- Status footer ----
        self.status_label = QLabel()
        self.status_label.setObjectName('statusBar')
        self.status = StatusAdapter(self.status_label)
        root_layout.addWidget(self.status_label)

    # ---------------- TAB 1: AUDIO ----------------
    def _build_audio_tab(self):
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setStyleSheet('QScrollArea { background: transparent; border: none; } QScrollArea > QWidget > QWidget { background: transparent; }')
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(0, 4, 4, 4)
        layout.setSpacing(12)

        # Spatial Audio Master Card
        spatial_card = Card(
            'Spatial Rendering',
            'Toggles live between 7.1 virtual surround FIR processing and clean stereo bypass.',
        )
        spatial_card.box.setSpacing(12)
        sp_grid = QGridLayout()
        sp_grid.setHorizontalSpacing(12)
        sp_grid.setVerticalSpacing(10)
        sp_grid.setContentsMargins(0, 2, 0, 4)
        sp_grid.setColumnStretch(1, 1)

        sp_label = QLabel('THX / 7.1 Spatial Audio')
        sp_label.setFixedWidth(180)
        self.spatial_switch = Switch(True)
        self.spatial_switch.toggled.connect(self._on_control_changed)
        sp_grid.addWidget(sp_label, 0, 0, Qt.AlignmentFlag.AlignVCenter)
        sp_grid.addWidget(self.spatial_switch, 0, 2, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

        mode_label = QLabel('Processing Engine')
        mode_label.setFixedWidth(180)
        self.mode_combo = QComboBox()
        self.mode_combo.setFixedWidth(320)
        self.mode_combo.addItems(['Classic (7.1 FIR)', 'Music candidate (experimental)'])
        self.mode_combo.setCurrentIndex(1 if self.processing_mode == 'music' else 0)
        self.mode_combo.currentIndexChanged.connect(self._on_mode_changed)
        _style_combo_popup(self.mode_combo)
        sp_grid.addWidget(mode_label, 1, 0, Qt.AlignmentFlag.AlignVCenter)
        sp_grid.addWidget(self.mode_combo, 1, 2, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

        ir_label = QLabel('IR Response Profile')
        ir_label.setFixedWidth(180)
        ir_label.setToolTip('Measured digital loopback IR from THX Spatial Audio 2.0.1.21 with wired Razer Hammerhead V3 (1532:058c).')
        self.ir_combo = QComboBox()
        self.ir_combo.setFixedWidth(320)
        self._ir_keys = list(PROFILES)
        for key in self._ir_keys:
            self.ir_combo.addItem(PROFILES[key]['label'])
        self.ir_combo.setCurrentIndex(self._ir_keys.index(self.ir_profile))
        self.ir_combo.currentIndexChanged.connect(self._on_ir_profile_changed)
        self.ir_combo.setEnabled(len(self._ir_keys) > 1)
        _style_combo_popup(self.ir_combo)
        sp_grid.addWidget(ir_label, 2, 0, Qt.AlignmentFlag.AlignVCenter)
        sp_grid.addWidget(self.ir_combo, 2, 2, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

        spatial_card.box.addLayout(sp_grid)
        layout.addWidget(spatial_card)

        # Enhancements Card (measured THX 2.0.1.21 filters)
        enh_card = Card(
            'Audio Enhancements (Measured THX 2.0.1.21 Curves)',
            'All sliders actively compose into the live PipeWire EQ graph and are protected by Auto Headroom.',
        )
        self.enh_controls = {}
        enh_specs = [
            ('bass_boost', 'Bass Boost', 'Linear low-band boost (31–125 Hz, +5.3 dB @ 62 Hz when set to 55).'),
            ('normalization', 'Sound Normalization', 'Gentle loudness contour & makeup (+1.86 dB RMS when set to 55).'),
            ('vocal_clarity', 'Vocal Clarity', 'Presence peaking filter (+7.5 dB @ 2 kHz, cuts 500 Hz & 8 kHz).'),
        ]
        for key, title, tip in enh_specs:
            box = QHBoxLayout()
            box.setSpacing(12)
            lbl = QLabel(title)
            lbl.setFixedWidth(165)
            lbl.setToolTip(tip)
            sw = Switch(False)
            sw.toggled.connect(self._on_control_changed)
            sl = Slider(vertical=False, low=0, high=100, step_scale=1, zero_mark=0)
            sl.set_real_value(55)
            sl.valueChanged.connect(self._on_control_changed)
            val = QLabel('55')
            val.setObjectName('valueLabel')
            val.setFixedWidth(34)
            val.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            box.addWidget(lbl)
            box.addWidget(sw)
            box.addWidget(sl, 1)
            box.addWidget(val)
            enh_card.box.addLayout(box)
            self.enh_controls[key] = (sw, sl, val)
        layout.addWidget(enh_card)

        # Output Levels Card
        lvl_card = Card('Output Levels & Protection')
        lvl_card.box.setSpacing(10)
        pre_row = QHBoxLayout()
        pre_row.setSpacing(12)
        pre_lbl = QLabel('Manual Preamp')
        pre_lbl.setFixedWidth(165)
        pre_row.addWidget(pre_lbl)
        self.preamp_slider = Slider(vertical=False, low=-24, high=0, step_scale=2, zero_mark=0)
        self.preamp_slider.valueChanged.connect(self._on_control_changed)
        self.preamp_val = QLabel('+0.0 dB')
        self.preamp_val.setObjectName('valueLabel')
        self.preamp_val.setFixedWidth(68)
        self.preamp_val.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        pre_row.addWidget(self.preamp_slider, 1)
        pre_row.addWidget(self.preamp_val)
        lvl_card.box.addLayout(pre_row)

        out_row = QHBoxLayout()
        out_row.setSpacing(12)
        out_lbl = QLabel('Output Attenuation')
        out_lbl.setFixedWidth(165)
        out_row.addWidget(out_lbl)
        self.output_slider = Slider(vertical=False, low=-12, high=0, step_scale=2, zero_mark=0)
        self.output_slider.valueChanged.connect(self._on_control_changed)
        self.output_val = QLabel('+0.0 dB')
        self.output_val.setObjectName('valueLabel')
        self.output_val.setFixedWidth(68)
        self.output_val.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        out_row.addWidget(self.output_slider, 1)
        out_row.addWidget(self.output_val)
        lvl_card.box.addLayout(out_row)

        hr_row = QHBoxLayout()
        hr_row.setSpacing(12)
        hr_lbl = QLabel('Auto EQ Headroom')
        hr_lbl.setFixedWidth(165)
        hr_row.addWidget(hr_lbl)
        hr_row.addStretch(1)
        self.reserve_label = QLabel('Applied headroom: +0.0 dB')
        self.reserve_label.setObjectName('muted')
        hr_row.addWidget(self.reserve_label)
        self.auto_switch = Switch(True)
        self.auto_switch.toggled.connect(self._on_control_changed)
        hr_row.addWidget(self.auto_switch)
        lvl_card.box.addLayout(hr_row)
        layout.addWidget(lvl_card)

        # System Service & Persistence Card
        svc_card = Card(
            'Background Service (Auto-start with OS)',
            'Runs Ozix headlessly via systemd user service, auto-detects Razer hardware, and reloads all saved effects on reboot.',
        )
        svc_row = QHBoxLayout()
        self.svc_state_label = QLabel('Checking systemd service…')
        self.svc_state_label.setObjectName('muted')
        svc_row.addWidget(self.svc_state_label, 1)
        self.svc_switch = Switch(False)
        self.svc_switch.toggled.connect(self._on_service_toggled)
        svc_row.addWidget(self.svc_switch)
        svc_card.box.addLayout(svc_row)
        layout.addWidget(svc_card)

        layout.addStretch(1)
        scroll.setWidget(tab)
        return scroll

    # ---------------- TAB 2: EQ ----------------
    def _build_eq_tab(self):
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(0, 4, 0, 0)
        layout.setSpacing(10)

        preset_card = Card('10-Band Equalizer & Presets')
        top = QHBoxLayout()
        top.setSpacing(8)
        top.addWidget(QLabel('EQ Enabled'))
        self.eq_enabled_switch = Switch(True)
        self.eq_enabled_switch.toggled.connect(self._on_control_changed)
        top.addWidget(self.eq_enabled_switch)
        top.addSpacing(14)
        top.addWidget(QLabel('Preset'))
        self.preset_combo = QComboBox()
        self.preset_combo.setPlaceholderText('Custom')
        self.preset_combo.currentIndexChanged.connect(self._on_preset_selected)
        _style_combo_popup(self.preset_combo)
        top.addWidget(self.preset_combo, 1)

        save_btn = QPushButton('Save As…')
        save_btn.clicked.connect(self._save_preset_dialog)
        top.addWidget(save_btn)

        flat_btn = QPushButton('Flat')
        flat_btn.clicked.connect(self._flatten_eq)
        top.addWidget(flat_btn)

        self.del_preset_btn = QPushButton('Delete')
        self.del_preset_btn.setObjectName('danger')
        self.del_preset_btn.clicked.connect(self._delete_preset)
        top.addWidget(self.del_preset_btn)
        preset_card.box.addLayout(top)

        # Vertical 10-band sliders
        grid = QHBoxLayout()
        grid.setSpacing(6)
        self.eq_sliders = []
        self.eq_labels = []
        self.eq_hz_labels = []
        for hz in UserEQ.FREQUENCIES:
            col = QVBoxLayout()
            col.setSpacing(6)
            val_lbl = QLabel('+0.0')
            val_lbl.setObjectName('valueLabel')
            val_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            sl = Slider(vertical=True, low=-12, high=12, step_scale=2, zero_mark=0)
            sl.valueChanged.connect(self._on_control_changed)
            hz_lbl = QLabel(f'{hz // 1000}k' if hz >= 1000 else str(hz))
            hz_lbl.setObjectName('muted')
            hz_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            col.addWidget(val_lbl)
            col.addWidget(sl, 1, Qt.AlignmentFlag.AlignHCenter)
            col.addWidget(hz_lbl)
            grid.addLayout(col, 1)
            self.eq_sliders.append(sl)
            self.eq_labels.append(val_lbl)
            self.eq_hz_labels.append(hz_lbl)
        preset_card.box.addLayout(grid, 1)

        self.effective_eq_label = QLabel('')
        self.effective_eq_label.setObjectName('muted')
        self.effective_eq_label.setWordWrap(True)
        preset_card.box.addWidget(self.effective_eq_label)

        layout.addWidget(preset_card, 1)
        return tab

    # ---------------- TAB 3: CALIBRATION ----------------
    def _build_calibration_tab(self):
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(0, 4, 0, 0)
        layout.setSpacing(10)

        ch_card = Card(
            '7.1 Per-Channel Gain Calibration',
            'Each slider directly scales the corresponding PipeWire channel mixer (source0..source7) in real time.',
        )
        grid = QGridLayout()
        grid.setHorizontalSpacing(24)
        grid.setVerticalSpacing(12)
        self.ch_sliders = []
        self.ch_labels = []
        # Clean 4x2 layout: Left/Front column vs Right/Surround column
        order = [(0, 0, 0), (1, 0, 1), (2, 1, 0), (3, 1, 1), (6, 2, 0), (7, 2, 1), (4, 3, 0), (5, 3, 1)]
        for ch_idx in range(8):
            sl = Slider(vertical=False, low=-12, high=12, step_scale=2, zero_mark=0)
            sl.valueChanged.connect(self._on_control_changed)
            val = QLabel('+0.0 dB')
            val.setObjectName('valueLabel')
            val.setFixedWidth(62)
            val.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            self.ch_sliders.append(sl)
            self.ch_labels.append(val)

        friendly = {
            0: 'FL (Front Left)', 1: 'FR (Front Right)',
            2: 'FC (Front Center)', 3: 'LFE (Subwoofer)',
            4: 'RL (Rear Left)', 5: 'RR (Rear Right)',
            6: 'SL (Side Left)', 7: 'SR (Side Right)',
        }
        for ch_idx, row, col in order:
            cell = QHBoxLayout()
            cell.setSpacing(8)
            lbl = QLabel(friendly[ch_idx])
            lbl.setFixedWidth(128)
            cell.addWidget(lbl)
            cell.addWidget(self.ch_sliders[ch_idx], 1)
            cell.addWidget(self.ch_labels[ch_idx])
            grid.addLayout(cell, row, col)
        ch_card.box.addLayout(grid)

        fc_row = QHBoxLayout()
        fc_row.addWidget(QLabel('Center Reference Boost (+4 dB extra on FC)'))
        fc_row.addStretch(1)
        self.center_switch = Switch(True)
        self.center_switch.toggled.connect(self._on_control_changed)
        fc_row.addWidget(self.center_switch)
        ch_card.box.addLayout(fc_row)
        layout.addWidget(ch_card)

        dist_card = Card(
            'Virtual Speaker Distance Trim',
            'Distance 53 is neutral (0.0 dB). Lower lifts surrounds (RL/RR/SL/SR) up to +2.0 dB; higher trims down to -3.0 dB.',
        )
        d_row = QHBoxLayout()
        d_row.addWidget(QLabel('Distance'))
        self.dist_slider = Slider(vertical=False, low=0, high=100, step_scale=1, zero_mark=53)
        self.dist_slider.set_real_value(53)
        self.dist_slider.valueChanged.connect(self._on_control_changed)
        self.dist_val = QLabel('53 (0.0 dB)')
        self.dist_val.setObjectName('valueLabel')
        self.dist_val.setFixedWidth(100)
        self.dist_val.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        d_row.addWidget(self.dist_slider, 1)
        d_row.addWidget(self.dist_val)
        dist_card.box.addLayout(d_row)

        reset_row = QHBoxLayout()
        reset_row.addStretch(1)
        reset_btn = QPushButton('Reset Calibration to Default')
        reset_btn.clicked.connect(self._reset_calibration)
        reset_row.addWidget(reset_btn)
        dist_card.box.addLayout(reset_row)
        layout.addWidget(dist_card)

        layout.addStretch(1)
        return tab

    # ---------------- State <-> UI ----------------
    def value(self):
        return UserEQ.validate({
            'enabled': self.eq_enabled_switch.isChecked(),
            'gains_db': [sl.real_value() for sl in self.eq_sliders],
            'preamp_db': self.preamp_slider.real_value(),
            'auto_headroom': self.auto_switch.isChecked(),
            'center_reference': self.center_switch.isChecked(),
            'output_gain_db': self.output_slider.real_value(),
            'spatial_enabled': self.spatial_switch.isChecked(),
            'bass_boost': self.enh_controls['bass_boost'][0].isChecked(),
            'bass_boost_level': self.enh_controls['bass_boost'][1].real_value(),
            'normalization': self.enh_controls['normalization'][0].isChecked(),
            'normalization_level': self.enh_controls['normalization'][1].real_value(),
            'vocal_clarity': self.enh_controls['vocal_clarity'][0].isChecked(),
            'vocal_clarity_level': self.enh_controls['vocal_clarity'][1].real_value(),
            'channel_gains_db': [sl.real_value() for sl in self.ch_sliders],
            'distance': self.dist_slider.real_value(),
        })

    def fill(self, setting):
        s = UserEQ.validate(setting)
        self.filling = True
        try:
            set_silently(self.eq_enabled_switch, self.eq_enabled_switch.setChecked, s['enabled'])
            set_silently(self.auto_switch, self.auto_switch.setChecked, s['auto_headroom'])
            set_silently(self.center_switch, self.center_switch.setChecked, s['center_reference'])
            set_silently(self.spatial_switch, self.spatial_switch.setChecked, s['spatial_enabled'])
            self.preamp_slider.set_real_value(s['preamp_db'])
            self.output_slider.set_real_value(s['output_gain_db'])
            self.dist_slider.set_real_value(s['distance'])

            for sl, val in zip(self.eq_sliders, s['gains_db']):
                sl.set_real_value(val)
            for sl, val in zip(self.ch_sliders, s['channel_gains_db']):
                sl.set_real_value(val)
            for key in ('bass_boost', 'normalization', 'vocal_clarity'):
                sw, sl, _ = self.enh_controls[key]
                set_silently(sw, sw.setChecked, s[key])
                sl.set_real_value(s[key + '_level'])
            self.dirty()
        finally:
            self.filling = False

    def dirty(self):
        if not hasattr(self, 'eq_labels'):
            return
        s = self.value()
        for sl, lbl in zip(self.eq_sliders, self.eq_labels):
            lbl.setText(f'{sl.real_value():+.1f}')
        for sl, lbl in zip(self.ch_sliders, self.ch_labels):
            lbl.setText(f'{sl.real_value():+.1f} dB')
        for key in ('bass_boost', 'normalization', 'vocal_clarity'):
            sw, sl, lbl = self.enh_controls[key]
            sl.setEnabled(sw.isChecked())
            lbl.setText(f'{int(round(sl.real_value()))}')
        self.preamp_val.setText(f'{s["preamp_db"]:+.1f} dB')
        self.output_val.setText(f'{s["output_gain_db"]:+.1f} dB')
        trim = UserEQ.distance_surround_trim_db(s['distance'])
        self.dist_val.setText(f'{int(round(s["distance"]))} ({trim:+.1f} dB)')

        headroom = (s['preamp_db'] if s['enabled'] else 0.0) if self.processing_mode == 'music' else UserEQ.compensation(s)
        self.reserve_label.setText(f'Applied headroom: {headroom:+.1f} dB')
        self.auto_switch.setEnabled(self.processing_mode != 'music')
        if hasattr(self, 'eq_hz_labels'):
            freqs = MusicEQ.FREQUENCIES if self.processing_mode == 'music' else UserEQ.FREQUENCIES
            for hz, lbl in zip(freqs, self.eq_hz_labels):
                lbl.setText(f'{hz // 1000}k' if hz >= 1000 else str(hz))

        active_enh = [
            name for key, name in (
                ('bass_boost', f'Bass Boost ({int(s["bass_boost_level"])})'),
                ('normalization', f'Normalization ({int(s["normalization_level"])})'),
                ('vocal_clarity', f'Vocal Clarity ({int(s["vocal_clarity_level"])})'),
            ) if s[key]
        ]
        if active_enh:
            composed = UserEQ.effective_gains_db(s)
            self.effective_eq_label.setText(
                'Active enhancements composed into DSP EQ • ' + ', '.join(active_enh)
                + f' · Peak band: {max(composed):+.1f} dB'
            )
        else:
            self.effective_eq_label.setText('No extra enhancements active; output EQ matches sliders above.')

    def _on_control_changed(self, *_args):
        if self.filling:
            return
        self.dirty()
        if not self.preview:
            self._auto_apply_timer.start()

    def _auto_apply(self):
        if not self.preview:
            self.apply()

    def _on_mode_changed(self, index):
        if self.child and self.child.poll() is None:
            set_silently(self.mode_combo, self.mode_combo.setCurrentIndex, 1 if self.processing_mode == 'music' else 0)
            self.status.set('Stop the engine before switching processing mode.')
            return
        self.processing_mode = 'music' if index == 1 else 'classic'
        self.dirty()

    def _on_ir_profile_changed(self, index):
        if self.child and self.child.poll() is None:
            set_silently(self.ir_combo, self.ir_combo.setCurrentIndex, self._ir_keys.index(self.ir_profile))
            self.status.set('Stop the engine before switching IR profile.')
            return
        self.ir_profile = self._ir_keys[index]
        self.dirty()

    def _refresh_headset_label(self):
        try:
            import Device
            sink = Device.physical()
            desc = (sink.get('description') or sink.get('name') or 'Stereo Audio Output').strip()
            props = sink.get('properties', {})
            vid = str(props.get('device.vendor.id', '')).lower().removeprefix('0x')
            pid = str(props.get('device.product.id', '')).lower().removeprefix('0x')
            usb_id = f' ({vid}:{pid})' if vid and pid else ''
            self.headset_label.setText(f'{desc}{usb_id} · THX 8ch IR')
        except Exception:
            self.headset_label.setText('No stereo output detected · THX 8ch IR')

    def _update_engine_buttons(self):
        child_running = bool(self.child and self.child.poll() is None)
        svc_active = bool(getattr(self, '_service_active', False))
        busy = child_running or svc_active
        self.start_btn.setEnabled(not busy)
        self.stop_btn.setEnabled(child_running)
        self.mode_combo.setEnabled(not busy)
        if hasattr(self, 'ir_combo'):
            self.ir_combo.setEnabled((not busy) and len(self._ir_keys) > 1)

    # ---------------- Presets ----------------
    def _refresh_presets(self):
        entries = [('flat', 'Default (Flat)', None)]
        for name, gains in UserEQ.BUILTIN_PRESETS.items():
            entries.append(('builtin', name, gains))
        for name in sorted(self.document['presets']):
            entries.append(('user', name, self.document['presets'][name]))
        self._preset_entries = entries
        blocker = QSignalBlocker(self.preset_combo)
        self.preset_combo.clear()
        for _, label, _ in entries:
            self.preset_combo.addItem(label)
        cur_gains = self.value()['gains_db']
        def quantize(gains):
            return [round(v * sl.step_scale) / sl.step_scale for v, sl in zip(gains, self.eq_sliders)]
        cur_q = quantize(cur_gains)
        selected = -1
        for i, (kind, _, data) in enumerate(entries):
            if kind == 'flat' and cur_q == [0.0] * 10:
                selected = i
                break
            if kind == 'builtin' and cur_q == quantize(data):
                selected = i
                break
            if kind == 'user' and cur_q == quantize(data['gains_db']):
                selected = i
                break
        self.preset_combo.setCurrentIndex(selected)
        del blocker
        self.del_preset_btn.setEnabled(selected >= 0 and entries[selected][0] == 'user')

    def _on_preset_selected(self, index):
        if self.filling or not (0 <= index < len(self._preset_entries)):
            return
        kind, name, data = self._preset_entries[index]
        cur = self.value()
        if kind == 'flat':
            cur['gains_db'] = [0.0] * 10
        elif kind == 'builtin':
            cur['gains_db'] = list(data)
            cur['enabled'] = True
        else:
            cur = copy.deepcopy(data)
        self.fill(cur)
        self.del_preset_btn.setEnabled(kind == 'user')
        if not self.preview:
            self.apply()

    def _flatten_eq(self):
        cur = self.value()
        cur['gains_db'] = [0.0] * 10
        self.fill(cur)
        self._refresh_presets()
        if not self.preview:
            self.apply()

    def _save_preset_dialog(self):
        name, ok = QInputDialog.getText(self, 'Save EQ Preset', 'Preset name:')
        if not ok or not name:
            return
        try:
            name = UserEQ.profile_name(name)
            if name in {'Default (Flat)', 'Flat', 'Flat'} or name in UserEQ.BUILTIN_PRESETS:
                raise ValueError('Choose a different name than a built-in preset.')
            candidate = copy.deepcopy(self.document)
            candidate['presets'][name] = self.value()
            UserEQ.save(self.path, candidate)
            self.document = candidate
            self._refresh_presets()
            self.status.set(f'Saved preset "{name}".')
        except Exception as err:
            QMessageBox.warning(self, 'Cannot save preset', str(err))

    def _delete_preset(self):
        idx = self.preset_combo.currentIndex()
        if not (0 <= idx < len(self._preset_entries)):
            return
        kind, name, _ = self._preset_entries[idx]
        if kind != 'user':
            return
        candidate = copy.deepcopy(self.document)
        candidate['presets'].pop(name, None)
        UserEQ.save(self.path, candidate)
        self.document = candidate
        self._refresh_presets()
        self.status.set(f'Deleted preset "{name}".')

    def _reset_calibration(self):
        cur = self.value()
        cur['channel_gains_db'] = [0.0] * 8
        cur['distance'] = 53.0
        cur['center_reference'] = True
        self.fill(cur)
        if not self.preview:
            self.apply()

    # ---------------- Systemd Service ----------------
    def _refresh_service_ui(self):
        info = _service_status()
        self._service_active = bool(info.get('active', False))
        if not info['supported']:
            set_silently(self.svc_switch, self.svc_switch.setChecked, False)
            self.svc_switch.setEnabled(False)
            self.svc_state_label.setText('Available on Linux with systemd user services.')
            self._update_engine_buttons()
            return
        self.svc_switch.setEnabled(True)
        set_silently(self.svc_switch, self.svc_switch.setChecked, info['enabled'])
        if info['enabled'] and info['active']:
            self.svc_state_label.setText('Service enabled & running · Restores saved config on login.')
        elif info['enabled']:
            self.svc_state_label.setText('Service enabled (not currently active) · Will start on login.')
        else:
            self.svc_state_label.setText('Service disabled · Click toggle to install & run on OS startup.')
        self._update_engine_buttons()

    def _on_service_toggled(self, checked):
        try:
            self.apply()
            if checked and self.child and self.child.poll() is None:
                self.stop()
                time.sleep(0.4)
            _set_service_enabled(checked)
            self._refresh_service_ui()
            if checked and self._service_active:
                self.status.set('Running via background service · Disable toggle above to control manually.')
            else:
                self.status.set('Background service updated.')
        except Exception as err:
            QMessageBox.warning(self, 'Service error', str(err))
            self._refresh_service_ui()

    def refresh_profiles(self):
        self._refresh_presets()

    def closeEvent(self, event):
        if self.tray and getattr(self.tray, 'ready', False) and not getattr(self.tray, 'failed', False):
            self.hide()
            event.ignore()
            return
        self.cleanup()
        event.accept()


def main(argv=None):
    parser = argparse.ArgumentParser(description='Ozix Spatial Audio Qt GUI')
    parser.add_argument('--settings', type=Path, default=UserEQ.config_path())
    parser.add_argument('--preview', action='store_true')
    parser.add_argument('--start-hidden', action='store_true')
    parser.add_argument('--music-candidate', action='store_true')
    parser.add_argument('--ir-profile', choices=tuple(PROFILES), default=DEFAULT_PROFILE)
    parser.add_argument('--check-files', action='store_true')
    args = parser.parse_args(argv)

    if args.check_files:
        integrity(ROOT)
        print('Runtime files verified.')
        return 0

    app = QApplication(sys.argv[:1])
    app.setStyle('Fusion')
    app.setApplicationName('Ozix Spatial Audio')
    app.setDesktopFileName('ozix-spatial-audio')
    app_icon = QIcon()
    for size in (16, 20, 22, 24, 32, 40, 48, 64, 96, 128, 256):
        p = ROOT / 'icons' / f'{size}.png'
        if p.exists():
            app_icon.addFile(str(p))
    if not app_icon.isNull():
        app.setWindowIcon(app_icon)
    win = Window(
        args.settings,
        preview=args.preview,
        start_hidden=args.start_hidden,
        processing='music' if args.music_candidate else 'classic',
        ir_profile=args.ir_profile,
    )
    if not args.start_hidden:
        win.show()
    signal.signal(signal.SIGINT, signal.SIG_DFL)
    return app.exec()


if __name__ == '__main__':
    raise SystemExit(main())
