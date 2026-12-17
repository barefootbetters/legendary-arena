#!/usr/bin/env python3
"""
excessive-violence.py — synthesize the "Excessive Violence" overspend hit.

The audio half of the WP-746 Excessive Violence VfxOverlay beat (the crimson
slash bloom, the burst of sword blades and the "EXCESSIVE VIOLENCE!" word),
played on the `excessiveViolenceFired` notable event: a player paid more attack
than a fight needed, and it unleashed their Excessive Violence abilities.

Two blades cross, then everything lands at once. It is the harshest clip in the
set on purpose — distorted, low and ragged — and the opposite of the clean,
bright strike-blocked clang: that one is a shield turning a blow away, this one is
the blow going through.

Timing follows the visual: the slash bloom peaks 30% into its 480 ms animation
(SLASH_MS in VfxOverlay.vue), about 0.14 s, so both blades are drawn before that
moment and the impact lands on it.

Original synthesis — no sample source — so the clip carries no third-party or
CC0 licence obligation at all (see wiki/sound-effects.md § Licensing posture),
matching the strike-blocked / transform / wound-gained originals.

Four layers (mono, 44.1 kHz):
  A. Two slashes  — noise swishes sweeping downward, one per crossed sword
  B. Blade scrape — inharmonic steel partials where the swords cross
  C. Impact       — a low punch dropping in pitch, driven into distortion
  D. Rip          — a ragged growl of torn noise that tails the hit

Dependencies: numpy only (no scipy — the band-pass is done in the FFT domain).

Regenerate the source WAV:
    python ewiki/sound-effects/excessive-violence.py excessive-violence.wav

Encode + upload to R2 (audio bytes are NEVER committed to git — D-24219, R2 is
the sole audio surface). Put excessive-violence.wav in a source dir, then:
    node scripts/upload-move-sfx-to-r2.mjs --src <that-dir>
The manifest key that plays it is `excessiveViolenceFired` in
apps/arena-client/src/audio/sfxManifest.ts →
https://images.legendary-arena.com/audio/sound-effects/excessive-violence.mp3
"""

import sys
import numpy as np

SAMPLE_RATE = 44100
DURATION_SECONDS = 0.95
RANDOM_SEED = 7460  # why: deterministic output — regenerating gives the same byte.

# why: the slash bloom's peak frame (30% of 480 ms). The hit lands here.
IMPACT_SECONDS = 0.14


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


def slash(time_axis, peak_seconds, width_seconds, generator):
    """
    Layer A — one blade through the air. Three noise bands peak one after another
    from high to low, so the swish sweeps DOWN like a blade passing the listener.
    """
    noise = generator.standard_normal(time_axis.shape[0])
    swish = np.zeros(time_axis.shape[0])
    bands = ((4200.0, 9500.0, -0.35, 1.0), (2200.0, 4800.0, 0.0, 0.95), (900.0, 2400.0, 0.4, 0.7))
    for low_hz, high_hz, offset, gain in bands:
        band = bandpass(noise, low_hz, high_hz)
        centre_seconds = peak_seconds + offset * width_seconds
        envelope = np.exp(-(((time_axis - centre_seconds) / (width_seconds * 0.55)) ** 2))
        swish += gain * band / np.max(np.abs(band)) * envelope
    return swish


def blade_scrape(time_axis, generator):
    """
    Layer B — steel crossing steel at the impact: clustered inharmonic partials,
    close enough to grind against each other, with a fast rasping flutter.
    """
    since_impact = np.clip(time_axis - (IMPACT_SECONDS - 0.012), 0.0, None)
    gate = (time_axis >= IMPACT_SECONDS - 0.012).astype(float)
    scrape = np.zeros(time_axis.shape[0])
    for frequency_hz in (1130.0, 1197.0, 1873.0, 2011.0, 2940.0, 3187.0, 4420.0, 5310.0):
        offset = generator.uniform(0.0, 2.0 * np.pi)
        # why: higher partials die sooner, as they do in real steel.
        tau_seconds = 0.16 * (1130.0 / frequency_hz) ** 0.6
        # why: a small downward bend — the blade dragging, not ringing like a bell.
        phase = 2.0 * np.pi * frequency_hz * (since_impact - 0.10 * since_impact ** 2) + offset
        scrape += np.sin(phase) * exponential_decay(since_impact, tau_seconds)
    rasp = 0.65 + 0.35 * np.sign(np.sin(2.0 * np.pi * 68.0 * since_impact))
    return scrape / 8.0 * gate * np.clip(since_impact / 0.002, 0.0, 1.0) * rasp


def impact(time_axis, generator):
    """
    Layer C — the hit: a punch falling from 240 Hz to 62 Hz with a crack of
    broadband noise on top, driven hard into tanh so it lands distorted. The
    distortion's harmonics are also what lets small speakers reproduce it.
    """
    since_impact = np.clip(time_axis - IMPACT_SECONDS, 0.0, None)
    gate = (time_axis >= IMPACT_SECONDS).astype(float)
    instantaneous_hz = 62.0 + 178.0 * np.exp(-since_impact / 0.045)
    phase = 2.0 * np.pi * np.cumsum(instantaneous_hz * gate) / SAMPLE_RATE
    # why: short — a long low tail booms on big speakers and vanishes on small ones.
    punch = np.sin(phase) * exponential_decay(since_impact, 0.075)
    crack = bandpass(generator.standard_normal(time_axis.shape[0]), 500.0, 5500.0)
    crack = crack / np.max(np.abs(crack)) * exponential_decay(since_impact, 0.022)
    return np.tanh(3.4 * (punch + 0.85 * crack)) * gate


def rip(time_axis, generator):
    """
    Layer D — the aftermath: mid-band noise chopped by an uneven low buzz, so it
    tears instead of hissing. This ragged tail is the "excessive" part.
    """
    since_impact = np.clip(time_axis - IMPACT_SECONDS, 0.0, None)
    gate = (time_axis >= IMPACT_SECONDS).astype(float)
    noise = bandpass(generator.standard_normal(time_axis.shape[0]), 350.0, 2600.0)
    noise = noise / np.max(np.abs(noise))
    buzz_hz = 74.0 - 34.0 * np.clip(since_impact / 0.45, 0.0, 1.0)
    buzz_phase = 2.0 * np.pi * np.cumsum(buzz_hz) / SAMPLE_RATE
    tear = np.clip(np.sin(buzz_phase) + 0.4 * np.sin(1.51 * buzz_phase), 0.0, None)
    return np.tanh(6.0 * noise * tear) * gate * exponential_decay(since_impact, 0.17)


def soft_clip(signal, drive=1.5):
    """Tanh saturation — heavier than the other clips, for a harsher edge."""
    return np.tanh(signal * drive) / np.tanh(drive)


def apply_edge_fades(signal, fade_in_ms=1.5, fade_out_ms=110.0):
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
        0.60 * slash(time_axis, 0.035, 0.045, generator)
        + 0.75 * slash(time_axis, 0.105, 0.045, generator)
        + 1.50 * blade_scrape(time_axis, generator)
        + 0.58 * impact(time_axis, generator)
        + 0.62 * rip(time_axis, generator)
    )
    mix = soft_clip(mix)
    mix = apply_edge_fades(mix)
    write_wav_16bit_mono(output_path, mix, peak_level=0.88)

    rms = float(np.sqrt(np.mean(mix ** 2)))
    print(f"wrote {output_path}  {DURATION_SECONDS:.2f}s  peak={np.max(np.abs(mix)):.3f}  rms={rms:.3f}")


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else "excessive-violence.wav"
    main(out)
