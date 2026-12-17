#!/usr/bin/env python3
"""
bystander-revealed.py — synthesize the "someone's in danger" civilian sting.

Played on the `bystanderRevealed` notable event (WP-602): a Bystander has just
come off the villain deck and been captured. It is the beat that SETS UP a
rescue, so it has to ask a question and leave it hanging: worried, small and
human-sized, never the full-orchestra doom of a Master Strike.

The shape is a gasp, then "oh no": a quick intake of breath, two short
string-like notes, and a third held a half-step higher, with a nervous tremolo.
It stops on that tension instead of resolving.

Original synthesis — no sample source — so the clip carries no third-party or
CC0 licence obligation at all (see wiki/sound-effects.md § Licensing posture),
matching the strike-blocked / transform / wound-gained originals.

Three layers (mono, 44.1 kHz):
  A. Gasp       — breath-shaped noise swelling fast and cutting off
  B. Strings    — two short stabs (A4, A4) then a held, trembling Bb4 over E4
  C. Heartbeat  — a soft low double thump under the held note

Dependencies: numpy only (no scipy — the band-pass is done in the FFT domain).

Regenerate the source WAV:
    python ewiki/sound-effects/bystander-revealed.py bystander-revealed.wav

Encode + upload to R2 (audio bytes are NEVER committed to git — D-24219, R2 is
the sole audio surface). Put bystander-revealed.wav in a source dir, then:
    node scripts/upload-move-sfx-to-r2.mjs --src <that-dir>
The manifest key that plays it is `bystanderRevealed` in
apps/arena-client/src/audio/sfxManifest.ts →
https://images.legendary-arena.com/audio/sound-effects/bystander-revealed.mp3
"""

import sys
import numpy as np

SAMPLE_RATE = 44100
DURATION_SECONDS = 1.15
RANDOM_SEED = 6020  # why: deterministic output — regenerating gives the same byte.

GASP_END_SECONDS = 0.15
HELD_NOTE_START_SECONDS = 0.42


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


def gasp(time_axis, generator):
    """
    Layer A — a sharp intake of breath. Noise through two mouth-shaped bands (a
    crude "hh-ah" vowel) that swells fast and stops dead: the cut-off is what
    makes it a gasp rather than a sigh.
    """
    noise = generator.standard_normal(time_axis.shape[0])
    throat = bandpass(noise, 900.0, 1500.0)
    mouth = bandpass(noise, 2300.0, 3800.0)
    breath = throat / np.max(np.abs(throat)) + 0.75 * mouth / np.max(np.abs(mouth))
    swell = np.clip(time_axis / GASP_END_SECONDS, 0.0, 1.0) ** 1.8
    release = np.where(time_axis > GASP_END_SECONDS, np.exp(-(time_axis - GASP_END_SECONDS) / 0.012), 1.0)
    return breath * swell * release


def string_tone(since_start, frequency_hz, generator):
    """
    A small bowed-string section: four slightly detuned voices, each a stack of
    harmonics rolling off like a muted string, with a shared shallow vibrato.
    """
    vibrato = 0.004 * np.sin(2.0 * np.pi * 6.2 * since_start) * np.clip(since_start / 0.15, 0.0, 1.0)
    phase = 2.0 * np.pi * np.cumsum(frequency_hz * (1.0 + vibrato)) / SAMPLE_RATE
    tone = np.zeros(since_start.shape[0])
    for detune in (-0.0035, -0.0012, 0.0014, 0.0038):
        offset = generator.uniform(0.0, 2.0 * np.pi)
        for harmonic in range(1, 11):
            # why: steeper than a raw saw (1/n) so the section sounds muted and
            # close, not like a buzzing synth.
            level = 1.0 / harmonic ** 1.45
            tone += level * np.sin(harmonic * (phase * (1.0 + detune) + offset))
    return tone / 4.0


def string_stab(time_axis, frequency_hz, start_seconds, generator):
    """A short plucked-bow note: quick attack, gone in about a tenth of a second."""
    since_start = np.clip(time_axis - start_seconds, 0.0, None)
    gate = (time_axis >= start_seconds).astype(float)
    attack = np.clip(since_start / 0.006, 0.0, 1.0)
    return string_tone(since_start, frequency_hz, generator) * gate * attack * exponential_decay(since_start, 0.070)


def held_question(time_axis, generator):
    """
    The unresolved note: Bb4 over E4 — a tritone, the classic "something is
    wrong" interval — with a tremolo that quickens like a pulse as it fades.
    """
    since_start = np.clip(time_axis - HELD_NOTE_START_SECONDS, 0.0, None)
    gate = (time_axis >= HELD_NOTE_START_SECONDS).astype(float)
    attack = np.clip(since_start / 0.010, 0.0, 1.0)
    tremolo_phase = 2.0 * np.pi * (10.0 * since_start + 4.0 * since_start ** 2)
    tremolo = 0.68 + 0.32 * np.cos(tremolo_phase)
    upper = string_tone(since_start, 466.16, generator)
    lower = string_tone(since_start, 329.63, generator)
    return (upper + 0.55 * lower) * gate * attack * tremolo * exponential_decay(since_start, 0.30)


def heartbeat(time_axis):
    """Layer C — a soft low "lub-dub" under the held note; felt more than heard."""
    beat = np.zeros(time_axis.shape[0])
    for start_seconds, gain in ((HELD_NOTE_START_SECONDS, 1.0), (HELD_NOTE_START_SECONDS + 0.17, 0.7)):
        since_start = np.clip(time_axis - start_seconds, 0.0, None)
        gate = (time_axis >= start_seconds).astype(float)
        attack = np.clip(since_start / 0.004, 0.0, 1.0)
        # why: 92 Hz with a quiet octave, so laptop and phone speakers that drop
        # the low end still carry a trace of the beat.
        thump = np.sin(2.0 * np.pi * 92.0 * since_start) + 0.35 * np.sin(2.0 * np.pi * 184.0 * since_start)
        beat += gain * thump * gate * attack * exponential_decay(since_start, 0.050)
    return beat


def soft_clip(signal, drive=2.0):
    """Gentle tanh saturation — glues the layers."""
    return np.tanh(signal * drive) / np.tanh(drive)


def apply_edge_fades(signal, fade_in_ms=2.0, fade_out_ms=90.0):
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

    mix = (
        0.34 * gasp(time_axis, generator)
        + 0.95 * string_stab(time_axis, 440.00, 0.17, generator)
        + 1.25 * string_stab(time_axis, 440.00, 0.29, generator)
        + 0.48 * held_question(time_axis, generator)
        + 0.30 * heartbeat(time_axis)
    )
    mix = soft_clip(mix)
    mix = apply_edge_fades(mix)
    write_wav_16bit_mono(output_path, mix, peak_level=0.85)

    rms = float(np.sqrt(np.mean(mix ** 2)))
    print(f"wrote {output_path}  {DURATION_SECONDS:.2f}s  peak={np.max(np.abs(mix)):.3f}  rms={rms:.3f}")


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else "bystander-revealed.wav"
    main(out)
