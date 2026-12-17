#!/usr/bin/env python3
"""
hero-ability.py — synthesize the "hero ability" power-up chime.

Played on the `heroEffectResolved` notable event (WP-697): a Hero's ability did
work the player could not see happen — a deck-top reveal, for example — and the
centre overlay names it. The chime says "your hero just did something".

It must stay LIGHT. The event also fires when a reveal misses ("left on top"), so
this is a bright, open, unresolved sparkle rather than a victory chord: stacked
fifths (D, A, E), with no major or minor third to call it a win or a loss. That
also keeps it apart from its neighbours — transform.py is the big major-triad
power surge, and combo-small is a two-note G-to-D sparkle that can land on the
same frame, which these notes sit in tune with.

Original synthesis — no sample source — so the clip carries no third-party or
CC0 licence obligation at all (see wiki/sound-effects.md § Licensing posture),
matching the strike-blocked / transform / wound-gained originals.

Three layers (mono, 44.1 kHz):
  A. Lift      — a soft airy swoosh rising into the last note (power gathering)
  B. Chime     — three quick glassy bell notes climbing in fifths
  C. Shimmer   — a faint high twinkle left hanging as the last note rings out

Dependencies: numpy only (no scipy — the band-pass is done in the FFT domain).

Regenerate the source WAV:
    python ewiki/sound-effects/hero-ability.py hero-ability.wav

Encode + upload to R2 (audio bytes are NEVER committed to git — D-24219, R2 is
the sole audio surface). Put hero-ability.wav in a source dir, then:
    node scripts/upload-move-sfx-to-r2.mjs --src <that-dir>
The manifest key that plays it is `heroEffectResolved` in
apps/arena-client/src/audio/sfxManifest.ts →
https://images.legendary-arena.com/audio/sound-effects/hero-ability.mp3
"""

import sys
import numpy as np

SAMPLE_RATE = 44100
DURATION_SECONDS = 0.80
RANDOM_SEED = 6970  # why: deterministic output — regenerating gives the same byte.

# why: D5, A5, E6 — stacked perfect fifths, as (frequency, start, gain). No
# third, so the chime is bright without announcing a win, and it stays in tune
# with the G/D combo-small cue.
CHIME_NOTES = (
    (587.33, 0.050, 0.75),
    (880.00, 0.125, 0.85),
    (1318.51, 0.200, 1.00),
)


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


def lift(time_axis, generator):
    """
    Layer A — a short airy rise: noise cross-fading from a low band to a high one
    as it swells, peaking on the last chime note so the notes seem thrown upward.
    """
    noise = generator.standard_normal(time_axis.shape[0])
    low_air = bandpass(noise, 700.0, 1800.0)
    high_air = bandpass(noise, 2500.0, 6500.0)
    progress = np.clip(time_axis / 0.20, 0.0, 1.0)
    air = (1.0 - progress) * low_air / np.max(np.abs(low_air)) + progress * high_air / np.max(np.abs(high_air))
    release = np.where(time_axis > 0.20, np.exp(-(time_axis - 0.20) / 0.06), 1.0)
    return air * progress ** 1.5 * release


def glass_note(time_axis, frequency_hz, start_seconds):
    """
    One struck-glass note: the fundamental, a soft octave, and a fast-fading
    upper partial that gives the attack its "ting". A slightly detuned twin makes
    the ring shimmer instead of sitting flat.
    """
    since_start = np.clip(time_axis - start_seconds, 0.0, None)
    gate = (time_axis >= start_seconds).astype(float)
    attack = np.clip(since_start / 0.003, 0.0, 1.0)
    angle = 2.0 * np.pi * frequency_hz * since_start
    ring = (0.72 * np.sin(angle) + 0.28 * np.sin(angle * 1.004)) * exponential_decay(since_start, 0.20)
    octave = 0.24 * np.sin(angle * 2.0) * exponential_decay(since_start, 0.11)
    ting = 0.16 * np.sin(angle * 4.07) * exponential_decay(since_start, 0.028)
    return (ring + octave + ting) * gate * attack


def chime(time_axis):
    """Layer B — three glass notes climbing in fifths, each a touch louder."""
    notes = np.zeros(time_axis.shape[0])
    for frequency_hz, start_seconds, gain in CHIME_NOTES:
        notes += gain * glass_note(time_axis, frequency_hz, start_seconds)
    return notes


def shimmer(time_axis):
    """Layer C — a faint high twinkle (E7 and A7) flickering as the last note fades."""
    since_start = np.clip(time_axis - 0.24, 0.0, None)
    gate = np.clip(since_start / 0.03, 0.0, 1.0)
    flicker = 0.5 + 0.5 * np.sin(2.0 * np.pi * 15.0 * since_start)
    tones = np.sin(2.0 * np.pi * 2637.02 * time_axis) + 0.5 * np.sin(2.0 * np.pi * 3520.0 * time_axis)
    return tones * flicker * gate * exponential_decay(since_start, 0.15)


def soft_clip(signal, drive=0.8):
    """Very mild tanh saturation — glues the layers while the bells stay clean."""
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
        0.16 * lift(time_axis, generator)
        + 0.60 * chime(time_axis)
        + 0.07 * shimmer(time_axis)
    )
    mix = soft_clip(mix)
    mix = apply_edge_fades(mix)
    # why: a lower peak than the other clips — this cue is meant to sit back.
    write_wav_16bit_mono(output_path, mix, peak_level=0.62)

    rms = float(np.sqrt(np.mean(mix ** 2)))
    print(f"wrote {output_path}  {DURATION_SECONDS:.2f}s  peak={np.max(np.abs(mix)):.3f}  rms={rms:.3f}")


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else "hero-ability.wav"
    main(out)
