#!/usr/bin/env python3
"""FIR/EQ graph with real 8-channel calibration, spatial bypass, and stereo protection."""
import json
import UserEQ
import MusicEQ
import OutputGuard
from CalibrationGraph import config as calibration_config, POSITIONS, CHANNEL_MAP, PROFILES, DEFAULT_PROFILE

SINK = 'blackshark.spatial.app'
OUTPUT = SINK + '.output'
DESCRIPTION = 'Ozix Spatial Audio'


def config(target, settings=None, processing="classic", ir_profile=DEFAULT_PROFILE):
    if processing not in {"classic", "music"}:
        raise ValueError("Unknown processing mode")
    original = calibration_config(target, ir_profile=ir_profile)
    prefix, encoded = original.split('context.modules = ', 1)
    modules = json.loads(encoded)
    args = modules[-1]['args']
    args['node.description'] = args['media.name'] = DESCRIPTION
    args['capture.props'].update({'node.name': SINK, 'node.description': DESCRIPTION})
    args['playback.props']['node.name'] = OUTPUT
    # Keep the stream alive without a target during a USB mode change. Only the
    # owned output's explicit target metadata is moved; no default is changed.
    args['playback.props'].update({
        'node.dont-move': False,
        'node.dont-reconnect': False,
        'node.dont-fallback': True,
        'node.linger': True,
    })
    graph = args['filter.graph']
    setting = UserEQ.defaults() if settings is None else UserEQ.validate(settings)
    controls = (MusicEQ.controls if processing == "music" else UserEQ.controls)(setting)

    # Convert all 8 input nodes (source0..source7) to mixer nodes so every channel
    # gain in Calibration genuinely scales its input in PipeWire (live-updatable).
    for i in range(8):
        src = next(node for node in graph['nodes'] if node['name'] == f'source{i}')
        src.update(label='mixer', control={'Gain 1': controls[f'source{i}:Gain 1']})
        graph['inputs'][i] = f'source{i}:In 1'

    # Route spatial mix (In 1) and clean stereo FL/FR bypass (In 2) into preMixL/R
    # so the AUDIO tab Spatial ON/OFF switch performs a real, click-free live bypass.
    signals = []
    for ear, dry_src in [('L', 'source0:Out'), ('R', 'source1:Out')]:
        premix = f'preMix{ear}'
        graph['nodes'].append({
            'type': 'builtin',
            'name': premix,
            'label': 'mixer',
            'control': {
                'Gain 1': controls[f'{premix}:Gain 1'],
                'Gain 2': controls[f'{premix}:Gain 2'],
            },
        })
        graph['links'].append({'output': f'mix{ear}:Out', 'input': f'{premix}:In 1'})
        graph['links'].append({'output': dry_src, 'input': f'{premix}:In 2'})

        pre = f'eqPre{ear}'
        graph['nodes'].append({
            'type': 'builtin',
            'name': pre,
            'label': 'mixer',
            'control': {'Gain 1': controls[f'{pre}:Gain 1']},
        })
        graph['links'].append({'output': f'{premix}:Out', 'input': f'{pre}:In 1'})
        previous = pre
        for i, hz in enumerate(MusicEQ.FREQUENCIES if processing == "music" else UserEQ.FREQUENCIES):
            name = f'eq{ear}{i}'
            graph['nodes'].append({
                'type': 'builtin',
                'name': name,
                'label': 'bq_peaking',
                'control': {
                    'Freq': hz,
                    'Q': MusicEQ.quality(hz) if processing == 'music' else UserEQ.Q,
                    'Gain': controls[f'{name}:Gain'],
                },
            })
            graph['links'].append({'output': f'{previous}:Out', 'input': f'{name}:In'})
            previous = name
        output = f'output{ear}'
        graph['nodes'].append({
            'type': 'builtin',
            'name': output,
            'label': 'mixer',
            'control': {'Gain 1': controls[f'{output}:Gain 1']},
        })
        if processing == 'classic':
            graph['links'].append({'output': f'{previous}:Out', 'input': f'{output}:In 1'})
        signals.append(f'{previous}:Out' if processing == 'music' else f'{output}:Out')

    OutputGuard.append(graph, signals, processing)
    if processing == 'music':
        for ear, signal in zip(['L', 'R'], list(graph['outputs'])):
            graph['links'].append({'output': signal, 'input': f'output{ear}:In 1'})
        graph['outputs'] = ['outputL:Out', 'outputR:Out']
    return prefix + 'context.modules = ' + json.dumps(modules, indent=2) + '\n'
