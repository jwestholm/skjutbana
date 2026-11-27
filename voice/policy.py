"""Default-deny semantic routing. No arbitrary keys, score actions, movement or text input."""
from __future__ import annotations
from dataclasses import dataclass
from voice.protocol import normalize

@dataclass(frozen=True)
class Action:
    kind: str
    value: str = ''

# Names require a measured spoken positive sample and an explicit destination, never a first matching title.
# Jimmy 2026-11-27: "Starta dart" must open Spel > Dart.  Vosk heard "starta"/"startar dag" for it live, so the
# spellings the recognisers actually produce are listed (whole-utterance match only).
VERIFIED_NAMES = {'dart': ('starta dart', 'starta darts', 'starta dartspelet', 'startar dart', 'starta dag', 'starta då')}
SAFE_TYPES = {'image', 'video', 'game', 'voice_settings'}
OPERATOR_TYPES = {'settings','camera_viewport_calibration','camera_scanport','camera_orientation_settings',
                  'scanport_preview','display_settings','visual_hits_settings','scanner_debug_settings',
                  'audio_peak_settings','physical_setup_settings','led_settings','transform_debug'}

def unwrap(scene):
    return getattr(scene, 'inner', scene)

def context(scene, operator=False):
    inner = unwrap(scene)
    game = getattr(inner, 'game', None)
    name = type(inner).__name__
    phase = getattr(game, 'phase', getattr(game, 'state', None))
    selected = None
    commands = {'avsluta': Action('exit'), 'kommandon': Action('help'), 'fler kommandon': Action('help_next')}
    if name == 'MenuScene':
        selected = inner._selected_entry()
        commands.update({k: Action('key',v) for k,v in {'upp':'up','ner':'down','vänster':'pageup',
                         'höger':'pagedown','nästa sida':'pagedown','föregående sida':'pageup'}.items()})
        if not inner._is_root(): commands['tillbaka'] = Action('key','escape')
        kind = type(selected).__name__
        allowed = (kind in ('MenuFolder','_BackEntry') or getattr(selected,'type',None) in SAFE_TYPES
                   or operator and getattr(selected,'type',None) in OPERATOR_TYPES)
        if allowed: commands['välj'] = Action('key','return')
        # Named entry commands are scoped to the menu and the measured name whitelist.
        if getattr(inner,'menu_data',None):
            def visit(node):
                if hasattr(node,'children'):
                    for child in node.children: visit(child)
                else:
                    for phrase in VERIFIED_NAMES.get(getattr(node,'id',''),()):
                        commands[phrase] = Action('open',node.id)
            visit(inner.menu_data.root)
    elif name == 'LoadingScene':
        commands['starta'] = Action('key','return')
    elif name in ('ImageScene','VideoScene'):
        commands.update({k:Action('key',v) for k,v in {'upp':'up','ner':'down','vänster':'left','höger':'right',
          'förstora':'=','förminska':'-','återställ bild':'r','tillbaka':'escape'}.items()})
        if name == 'VideoScene': commands['pausa'] = Action('key','space')
    elif name == 'VoiceSettingsScene':
        if not inner.practice:
            commands.update({k:Action('key',v) for k,v in {'upp':'up','ner':'down','välj':'return','tillbaka':'escape'}.items()})
            if inner.row == 1: commands.pop('välj',None)  # operator privilege requires the keyboard
        else:
            commands.update({'nästa sida':Action('key','right'),'föregående sida':Action('key','left'),
                             'tillbaka':Action('key','escape')})
    elif game is not None:
        # Opt in on the game, not on GameScene. Unknown games get only exit/help.
        try:
            raw = getattr(game,'voice_commands', {})
            if callable(raw): raw = raw()
        except Exception:raw={}  # a broken optional provider must not crash the game loop
        if not isinstance(raw,dict):raw={}
        if getattr(game,'confirm',None) is not None or getattr(game,'pending',None) is not None or phase in ('review','confirm'):raw={}
        # Jimmy 2026-11-27: no listening at all while shooting - only in a game's menu-like phases (setup, game
        # over, rules).  An empty game list means deaf: not even "avsluta"/"kommandon"; the worker then idles.
        if not raw:
            commands = {}
        for phrase, value in raw.items():
            if not isinstance(phrase,str) or not isinstance(value,str):continue
            if normalize(phrase) in ('ångra','rätta','miss','bekräfta pil','ändra senaste pil','skjut om'): continue
            if value == 'previous_page': commands[phrase] = Action('local',value)
            elif value.startswith('restart:'): commands[phrase] = Action('restart',value.split(':',1)[1])
            elif value != 'escape': commands[phrase] = Action('key',value)
    elif name in ('AudioPeakSettingsScene','CalibrateViewportScene','CameraTestScene','DisplaySettingsScene'):
        commands['tillbaka'] = Action('key','escape')
        if operator:
            commands.update({k:Action('key',v) for k,v in {'vänster':'left','höger':'right','upp':'up','ner':'down'}.items()})
    elif name == 'ScanportPreview': commands['tillbaka'] = Action('key','escape')
    # Revision covers phase, selection and dialogs, not just the scene class.
    rows = getattr(game,'setup_rows',lambda:[])() if phase == 'setup' else []
    row = getattr(game,'setup_row',0)
    row_key = rows[row % len(rows)][2] if rows else None
    basis = (id(scene),phase,getattr(game,'show_rules',False),getattr(game,'confirm',None) is not None,
             getattr(game,'pending',None) is not None,getattr(game,'setup_page',0),row,row_key,getattr(inner,'row',None),getattr(inner,'practice',False),getattr(inner,'page',None),
             (type(selected).__name__,getattr(selected,'id',None)),tuple(getattr(inner,'index_stack',[])),operator,tuple(sorted(commands.items())))
    return basis, commands
