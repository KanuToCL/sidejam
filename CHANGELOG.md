# Sidejam releases

The [VERSION](VERSION) file supplies the version displayed by the desktop app.
Releases use matching `vMAJOR.MINOR.PATCH` Git tags. While Sidejam is pre-1.0,
minor releases may change setup or file formats; patch releases are for fixes.

## [0.2.0](https://github.com/KanuToCL/sidejam/releases/tag/v0.2.0) · 2026-12-13

- Add a playback-only metronome to Live, Mic + loop and Takes playback,
  with its own level fader and a beat indicator. Default off.
- Adjust tempo, tap tempo, choose a meter, subdivision, accent and sound,
  or restart on beat 1 without stopping playback. M toggles; T taps.
- Keep time from output samples, independent of model generation and FX.
  Microphone and loop sends and saved WAVs remain unchanged.

## [0.1.2](https://github.com/KanuToCL/sidejam/releases/tag/v0.1.2) · 2026-12-13

- Discover connected or removed WASAPI devices while idle without restarting.
  Opening **Audio & engine** rescans immediately; **Refresh devices** is also available.
- Keep the selected endpoint and output pair through device renumbering.
  A disconnected route requires a new selection instead of silent substitution.
- Show device sample rates and explain mismatches before starting Live.

## [0.1.1](https://github.com/KanuToCL/sidejam/releases/tag/v0.1.1) · 2026-12-13

- Download a Windows x64 ZIP with the CUDA engine and effects already built.
  Setup installs Python and the NVIDIA libraries inside the extracted folder.
  No Git, Visual Studio, Python install or CUDA Toolkit is required.
- Verify the setup tool, pinned dependencies and selected model before use.
  Run an engine and DSP startup check before the large model download.
- Give the music more visual emphasis with a quieter version label, byline
  and LinkedIn QR icon. The QR itself stays high-contrast for scanning.
- Idle ribbons now drift in a slow travelling wave. Animation pauses in FX,
  behind dialogs and when hidden, and respects reduced-motion preferences.
  The input and accompaniment meters still report audio only.

## [0.1.0](https://github.com/KanuToCL/sidejam/releases/tag/v0.1.0) · 2026-12-13

First public source release for Windows x64 and NVIDIA CUDA.

- Play with generated accompaniment using a mic, with or without a WAV loop.
- Explore 64 styles, vary the arrangement and choose accompaniment roles.
- Render takes from audio, demo chords or text and audition the generated part.
- Process the generated and microphone returns with separate EQ, delay and reverb.
- Use verified Q8 or FP16 downloads, import compatible GGUFs or run Live on a DGX Spark.
- Click the creator credit below the title to reveal a LinkedIn QR code.
