"""
Retro 8-bit audio for TrueFront.
All sounds generated procedurally with numpy — no external files needed.
Fails silently if mixer is unavailable.
"""
import numpy as np
import pygame

RATE = 22050

_ok           = False
_sfx          = {}
_music        = {}
_music_sound  = None

# ── Note table (Hz) ──────────────────────────────────────────────────
NOTE = {
    'R' : 0,
    'A2': 110.00, 'B2': 123.47,
    'C3': 130.81, 'D3': 146.83, 'E3': 164.81, 'F3': 174.61,
    'G3': 196.00, 'A3': 220.00, 'B3': 246.94,
    'C4': 261.63, 'D4': 293.66, 'E4': 329.63, 'F4': 349.23,
    'G4': 392.00, 'A4': 440.00, 'B4': 493.88,
    'C5': 523.25, 'D5': 587.33, 'E5': 659.25, 'G5': 783.99,
}


# ── Low-level generators ─────────────────────────────────────────────

def _env(n, att_s=0.008, rel_s=0.035):
    """Simple attack-release envelope to kill clicks."""
    att = min(int(att_s * RATE), n // 4)
    rel = min(int(rel_s * RATE), n // 4)
    e = np.ones(n, dtype=np.float32)
    if att: e[:att]  = np.linspace(0, 1, att)
    if rel: e[-rel:] = np.linspace(1, 0, rel)
    return e


def _note(freq, dur, vol=0.22, shape='square'):
    n = max(1, int(RATE * dur))
    if freq == 0:
        return np.zeros(n, dtype=np.float32)
    t = np.arange(n, dtype=np.float32) / RATE
    if shape == 'square':
        raw = np.sign(np.sin(2 * np.pi * freq * t)).astype(np.float32)
    elif shape == 'triangle':
        ph  = (t * freq) % 1.0
        raw = (2 * np.abs(2 * ph - 1) - 1).astype(np.float32)
    else:
        raw = np.sin(2 * np.pi * freq * t).astype(np.float32)
    return raw * _env(n) * vol


def _sweep(f0, f1, dur, vol=0.25, shape='square'):
    n    = max(1, int(RATE * dur))
    freq = np.linspace(f0, f1, n, dtype=np.float32)
    ph   = np.cumsum(freq) / RATE * 2 * np.pi
    if shape == 'square':
        raw = np.sign(np.sin(ph)).astype(np.float32)
    else:
        raw = np.sin(ph).astype(np.float32)
    return raw * _env(n, rel_s=0.02) * vol


def _noise(dur, vol=0.22, sweep=None):
    n   = max(1, int(RATE * dur))
    raw = np.random.default_rng().uniform(-1, 1, n).astype(np.float32)
    if sweep:
        f0, f1 = sweep
        freq   = np.linspace(f0, f1, n, dtype=np.float32)
        ph     = np.cumsum(freq) / RATE * 2 * np.pi
        tone   = np.sign(np.sin(ph)).astype(np.float32)
        raw    = raw * 0.55 + tone * 0.45
    return raw * _env(n, rel_s=0.025) * vol


def _to_sound(arr):
    data   = np.clip(arr * 32767, -32767, 32767).astype(np.int16)
    stereo = np.column_stack([data, data])
    return pygame.sndarray.make_sound(stereo)


def _seq_to_sound(seq, bpm, shape='square', vol=0.20):
    """Build a loopable music sound from a note sequence."""
    beat   = 60.0 / bpm
    chunks = [_note(NOTE[n], b * beat, vol=vol, shape=shape) for n, b in seq]
    data   = np.concatenate(chunks)
    # Smooth loop boundary
    fade   = min(int(0.05 * RATE), len(data) // 8)
    data[-fade:] *= np.linspace(1, 0, fade)
    data[:fade]  *= np.linspace(0, 1, fade)
    return _to_sound(data)


# ── Melodies ─────────────────────────────────────────────────────────
# All in A-minor / A-minor pentatonic for consistency

# Menu: slow & atmospheric (triangle)
_MENU = [
    ('A2',4),('R',1),('E3',3),('G3',3),
    ('A3',4),('R',1),('G3',2),('E3',2),
    ('D3',3),('R',1),('A3',2),('G3',2),
    ('E3',3),('R',1),('A2',5),('R',2),
]

# Ch2 combat: fast & aggressive (square, A minor pentatonic)
_CH2 = [
    ('A4',0.5),('C5',0.5),('A4',0.5),('G4',0.5),
    ('E4',0.5),('R',0.5),('A4',0.5),('A4',0.5),
    ('E5',0.5),('D5',0.5),('C5',0.5),('A4',0.5),
    ('G4',0.5),('E4',0.5),('D4',0.5),('R',0.5),
    ('E4',0.5),('G4',0.5),('A4',0.5),('C5',0.5),
    ('A4',0.5),('G4',0.5),('E4',0.5),('D4',0.5),
    ('E4',0.5),('G4',0.5),('A4',1.0),('R',0.5),
    ('G4',0.5),('E4',0.5),('D4',0.5),('R',0.5),
]

# Ch3 emotional: slow & sad (triangle)
_CH3 = [
    ('A3',2),('C4',2),('E4',1.5),('D4',0.5),
    ('C4',2),('B3',1.5),('A3',0.5),('R',1),
    ('G3',2),('A3',2),('C4',1.5),('B3',0.5),
    ('A3',2),('G3',1),('A3',2),('R',1),
    ('E4',2),('D4',2),('C4',1.5),('B3',0.5),
    ('A3',3),('R',1),('G3',1),('A3',3),('R',2),
]


# ── Public API ───────────────────────────────────────────────────────

def init():
    global _ok
    try:
        pygame.mixer.pre_init(frequency=RATE, size=-16, channels=2, buffer=1024)
        if not pygame.mixer.get_init():
            pygame.mixer.init(frequency=RATE, size=-16, channels=2, buffer=1024)
        pygame.mixer.set_num_channels(16)
        _ok = True
    except Exception:
        return

    # Sound effects
    _sfx['shoot']      = _to_sound(_sweep(680, 160, 0.07,  vol=0.30))
    _sfx['kill_enemy'] = _to_sound(_noise(0.13, vol=0.32, sweep=(520, 70)))
    _sfx['kill_civ']   = _to_sound(_sweep(440, 220, 0.24, vol=0.24, shape='triangle'))
    _sfx['missed']     = _to_sound(_sweep(300, 80,  0.18, vol=0.22))
    _sfx['saved']      = _to_sound(_sweep(330, 660, 0.16, vol=0.20, shape='triangle'))
    _sfx['drone_hit']  = _to_sound(_noise(0.12, vol=0.30, sweep=(600, 100)))

    # Music tracks
    _music['menu'] = _seq_to_sound(_MENU, bpm=54,  shape='triangle', vol=0.16)
    _music['ch2']  = _seq_to_sound(_CH2,  bpm=158, shape='square',   vol=0.19)
    _music['ch3']  = _seq_to_sound(_CH3,  bpm=70,  shape='triangle', vol=0.15)


def play_sfx(name):
    if not _ok: return
    s = _sfx.get(name)
    if s: s.play()


def play_music(name, loops=-1):
    global _music_sound
    if not _ok: return
    stop_music()
    m = _music.get(name)
    if m:
        _music_sound = m
        m.set_volume(0.28)
        m.play(loops=loops)


def stop_music():
    global _music_sound
    if _music_sound:
        _music_sound.stop()
        _music_sound = None


def set_music_volume(vol):
    if _music_sound:
        _music_sound.set_volume(max(0.0, min(1.0, float(vol))))
