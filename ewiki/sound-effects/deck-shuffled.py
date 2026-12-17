#!/usr/bin/env python3
"""
deck-shuffled.py — synthesize the "deck reshuffled" card riffle.

Played on the `deckReshuffled` notable event (WP-642): a start-of-turn draw
emptied the player's hero deck, so the discard pile was shuffled back into it.
It is INFORMATION, not a threat — calm, dry and papery, with no tune and no
drama, so it can repeat many times in a match without wearing on the player.

Original synthesis — no sample source — so the clip carries no third-party or
CC0 licence obligation at all (see wiki/sound-effects.md § Licensing posture),
matching the strike-blocked / transform / wound-gained originals.

A real riffle is not a continuous hiss: it is dozens of separate card edges
snapping down one after another, too fast to count. So the clip is built from
individual card snaps, in the order a person hears them (mono, 44.1 kHz):
  A. Riffle     — two half-decks interleaving: alternating snaps that speed up
  B. Bridge     — the arched cards cascading flat: softer, faster snaps
  C. Paper air  — a faint breath of noise under both, the cards moving air
  D. Square-up  — two short knocks as the deck is tapped square on the table

Dependencies: numpy only (no scipy — the band-pass is done in the FFT domain).

Regenerate the source WAV:
    python ewiki/sound-effects/deck-shuffled.py deck-shuffled.wav

Encode + upload to R2 (audio bytes are NEVER committed to git — D-24219, R2 is
the sole audio surface). Put deck-shuffled.wav in a source dir, then:
    node scripts/upload-move-sfx-to-r2.mjs --src <that-dir>
The manifest key that plays it is `deckReshuffled` in
apps/arena-client/src/audio/sfxManifest.ts →
https://images.legendary-arena.com/audio/sound-effects/deck-shuffled.mp3
"""

import sys
import numpy as np

SAMPLE_RATE = 44100
DURATION_SECONDS = 1.20
RANDOM_SEED = 6420  # why: deterministic output — regenerating gives the same byte.

RIFFLE_START_SECONDS = 0.02
RIFFLE_END_SECONDS = 0.56
BRIDGE_START_SECONDS = 0.59
BRIDGE_END_SECONDS = 0.87
SNAP_SECONDS = 0.030


def make_time_axis(duration_seconds):
    return np.linspace(0.0, duration_seconds, int(SAMPLE_RATE * duration_seconds), endpoint=False)


def exponential_decay(time_axis, tau_seconds):
    """A simple exponential amplitude envelope, 1.0 at t=0."""
    return np.exp(-time_axis / tau_seconds)


def bandpass(signal, low_hz, high_hz, taper_hz=300.0):
    """FFT-domain band-pass (numpy only) with cosine-tapered edges so it does not ring."""
    spectrum = np.fft.rfft(signal)
    frequencies = np.fft.rfftfreq(signal.shape[0], d=1.0 / SAMPLE_RATE)
    rise = np.clip((frequencies - (low_hz - taper_hz)) / taper_hz, 0.0, 1.0)
    fall = np.clip(((high_hz + taper_hz) - frequencies) / taper_hz, 0.0, 1.0)
    mask = 0.25 * (1.0 - np.cos(np.pi * rise)) * (1.0 - np.cos(np.pi * fall))
    return np.fft.irfft(spectrum * mask, n=signal.shape[0])


def card_snap(generator, centre_hz, tau_seconds):
    """
    One card edge snapping down: a few milliseconds of band-passed noise (the
    paper) over a tiny damped thud (the stiff card flexing). The thud is what
    separates a card from a click.
    """
    time_axis = make_time_axis(SNAP_SECONDS)
    paper = bandpass(generator.standard_normal(time_axis.shape[0]), centre_hz * 0.55, centre_hz * 1.9)
    paper = paper / np.max(np.abs(paper)) * exponential_decay(time_axis, tau_seconds)
    # why: every card flexes at its own pitch. One shared pitch turns the riffle into
    # a row of tuned plinks instead of paper.
    flex_hz = generator.uniform(260.0, 900.0)
    flex = np.sin(2.0 * np.pi * flex_hz * time_axis) * exponential_decay(time_axis, tau_seconds * 1.6)
    # why: a 0.3 ms attack — instant onsets read as digital clicks, not paper.
    attack = np.clip(time_axis / 0.0003, 0.0, 1.0)
    return (paper + 0.22 * flex) * attack


def add_at(track, sound, start_seconds, gain):
    """Mix a short sound into the track at a start time, clipped to the track's end."""
    start = int(start_seconds * SAMPLE_RATE)
    end = min(start + sound.shape[0], track.shape[0])
    track[start:end] += gain * sound[: end - start]


def riffle(track, generator):
    """
    Layer A — two half-decks interleaving. Snaps alternate between a slightly
    brighter and a slightly darker hand and speed up as the thumbs let go.
    """
    snap_count = 38
    for index in range(snap_count):
        progress = index / (snap_count - 1)
        # why: the exponent below 1 spaces the first snaps wide and packs the last
        # ones tight — the accelerating "trrrrrip" that makes a riffle a riffle.
        position = progress ** 0.80
        jitter = generator.uniform(-0.0045, 0.0045)
        start_seconds = RIFFLE_START_SECONDS + position * (RIFFLE_END_SECONDS - RIFFLE_START_SECONDS) + jitter
        hand_hz = 3300.0 if index % 2 == 0 else 2650.0
        centre_hz = hand_hz * (1.0 + 0.22 * progress) * generator.uniform(0.90, 1.10)
        # why: swell in, then ease off at the end, with uneven thumb pressure.
        gain = (0.50 + 0.50 * np.sin(np.pi * (0.15 + 0.75 * progress))) * generator.uniform(0.45, 1.0)
        add_at(track, card_snap(generator, centre_hz, 0.0034), max(start_seconds, 0.0), gain)


def bridge(track, generator):
    """Layer B — the arched deck cascading flat: softer, darker, much faster snaps."""
    snap_count = 42
    for index in range(snap_count):
        progress = index / (snap_count - 1)
        start_seconds = BRIDGE_START_SECONDS + progress * (BRIDGE_END_SECONDS - BRIDGE_START_SECONDS)
        start_seconds += generator.uniform(-0.002, 0.002)
        centre_hz = (2500.0 - 800.0 * progress) * generator.uniform(0.88, 1.12)
        gain = 0.62 * np.sin(np.pi * (0.12 + 0.80 * progress)) * generator.uniform(0.6, 1.0)
        add_at(track, card_snap(generator, centre_hz, 0.0042), start_seconds, gain)


def paper_air(time_axis, generator):
    """Layer C — a faint breath of moving paper under the riffle and the bridge."""
    noise = bandpass(generator.standard_normal(time_axis.shape[0]), 1400.0, 6000.0)
    noise = noise / np.max(np.abs(noise))
    riffle_swell = np.exp(-(((time_axis - 0.34) / 0.17) ** 2))
    bridge_swell = np.exp(-(((time_axis - 0.73) / 0.10) ** 2))
    return noise * (0.55 * riffle_swell + 0.8 * bridge_swell)


def square_up(track, generator):
    """Layer D — two soft knocks: the deck tapped square on the table, then settled."""
    time_axis = make_time_axis(0.12)
    for start_seconds, gain in ((0.965, 0.62), (1.075, 0.36)):
        wood = np.sin(2.0 * np.pi * 190.0 * time_axis) * exponential_decay(time_axis, 0.018)
        wood += 0.5 * np.sin(2.0 * np.pi * 415.0 * time_axis) * exponential_decay(time_axis, 0.010)
        edge = bandpass(generator.standard_normal(time_axis.shape[0]), 900.0, 4200.0)
        edge = edge / np.max(np.abs(edge)) * exponential_decay(time_axis, 0.006)
        attack = np.clip(time_axis / 0.0006, 0.0, 1.0)
        add_at(track, (0.62 * wood + 0.60 * edge) * attack, start_seconds, gain)


def soft_clip(signal, drive=2.2):
    """Gentle tanh saturation — evens out the loudest snaps so none pokes through."""
    return np.tanh(signal * drive) / np.tanh(drive)


def apply_edge_fades(signal, fade_in_ms=1.0, fade_out_ms=50.0):
    """Kill start/end clicks (the encode step adds its own 80 ms tail fade too)."""
    out = signal.copy()
    fade_in = int(SAMPLE_RATE * fade_in_ms / 1000.0)
    fade_out = int(SAMPLE_RATE * fade_out_ms / 1000.0)
    out[:fade_in] *= np.linspace(0.0, 1.0, fade_in)
    out[-fade_out:] *= np.linspace(1.0, 0.0, fade_out)
    return out


def write_wav_16bit_mono(path, signal, peak_level):
    import wave

    peak = float(np.max(np.abs(signal)))
    normalized = signal / peak * peak_level if peak > 0 else signal
    samples = np.int16(np.clip(normalized, -1.0, 1.0) * 32767)
    with wave.open(path, "w") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(SAMPLE_RATE)
        wav.writeframes(samples.tobytes())


def main(output_path):
    generator = np.random.default_rng(RANDOM_SEED)
    time_axis = make_time_axis(DURATION_SECONDS)

    mix = np.zeros(time_axis.shape[0])
    riffle(mix, generator)
    bridge(mix, generator)
    mix += 0.16 * paper_air(time_axis, generator)
    square_up(mix, generator)
    mix = soft_clip(mix)
    mix = apply_edge_fades(mix)
    # why: well under the other clips — a calm informational cue, not an event sting.
    write_wav_16bit_mono(output_path, mix, peak_level=0.64)

    rms = float(np.sqrt(np.mean(mix ** 2)))
    print(f"wrote {output_path}  {DURATION_SECONDS:.2f}s  peak={np.max(np.abs(mix)):.3f}  rms={rms:.3f}")


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else "deck-shuffled.wav"
    main(out)
