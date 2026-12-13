# Sidejam inserts

Windows x64, C++17. No third-party DSP libraries, device access or file I/O.
This is the Sidejam in-process DSP core, not a VST binary.

## Rebuild

Stop Sidejam before replacing a loaded DLL. From an **x64 Native Tools
Command Prompt for VS 2022** in this folder:

```bat
set "DSP=%CD%"
if not exist "%TEMP%\SidejamBuild" mkdir "%TEMP%\SidejamBuild"
pushd "%TEMP%\SidejamBuild"
cl /nologo /std:c++17 /EHsc /MT /O2 /W4 /LD "%DSP%\fx.cpp" /link /OUT:"%DSP%\jamfx.dll" /IMPLIB:jamfx.lib
popd
```

To run the device-free checks, from the **Sidejam root** run
`python -m unittest discover -s tests -p test_dsp.py` with NumPy installed.

## Calling convention

- `void* fx_create(int sample_rate)`: one state per stream; returns null on
  allocation failure or outside 32,000–192,000 Hz. Create outside the callback.
- `void fx_process(void* state, float* interleaved, int frames, const float* params)`:
  modifies **frames** stereo pairs (L,R,L,R…) in place. Supply finite float32
  samples and ten contiguous float32 settings; no concurrent calls per state.
- `void fx_destroy(void* state)`: release once after all processing has stopped.
  Recreate for a different sample rate. All three are C exports.

| Index | Parameter | Range |
|---|---|---|
| 0–2 | Bell center, gain, Q | 40–16,000 Hz (capped at 0.49 × sample rate), −12…12 dB, 0.3–8 |
| 3–6 | Time, feedback, delay mix, ping-pong | 40–1,500 ms, 0–0.85, 0–0.6, 0/1 |
| 7–9 | Room/Plate, nominal decay, reverb mix | 0/1, 0.3–6 seconds, 0–0.6 |

Signal order is bell → delay → reverb. Mix is a linear dry/wet crossfade.
Zero gain or zero mix immediately bypasses the corresponding stage and clears
its history. Full bypass leaves samples bit-identical. Allow headroom at the
host: the output is **not** clipped or limited and may exceed ±1. The host can
feed zeros to render tails; there is no automatic tail flush.

## Algorithms

- **Bell**: topology-preserving state-variable peaking filter. Gain is
  specified at the center; independently stored left and right state.
- **Delay**: taps rounded to the closest sample. Standard mode preserves
  stereo; ping-pong averages fresh input to the first left tap, then swaps
  channels at every feedback pass.
- **Room / Plate**: original algorithmic spaces, not physical models or
  convolution. Each uses an eight-line feedback delay network, normalized
  Hadamard mixing, all-pass input diffusion and low-pass damping. Plate uses
  four diffusion stages per channel instead of two, longer paths and less
  high-frequency loss. Both networks stay warm while reverb is enabled.
  For a line of length D seconds the feedback scalar is
  `0.001^(D / decay_seconds)`. This targets a low-frequency 60 dB decay;
  damping shortens the broadband decay. The wet taps are energy compensated.

The processing loop uses fixed-size stack values and preallocated delay
storage. First settings take effect immediately. In-use parameter edits
ramp for 15 ms; time changes crossfade taps, and Room/Plate transitions
crossfade for 40 ms. Bypass itself is immediate, not a tail-preserving fade.
