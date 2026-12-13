![Sidejam v0.2.0 in Live mode with a webcam mic, a bass loop and Drums selected at 48 kHz](docs/live.png)

# Sidejam

**You play the riff. Sidejam plays along.**

Drop in a bass line. Ask for tight, dry drums. Pick up your guitar and change the rhythm halfway through. Sidejam listens to the loop and your playing together, generating accompaniment on your own NVIDIA GPU with Google's [Magenta RealTime 3](https://huggingface.co/google/magenta-realtime-3).

**[Download Sidejam v0.2.0 for Windows x64](https://github.com/KanuToCL/sidejam/releases/download/v0.2.0/Sidejam-0.2.0-windows-x64.zip)** · [SHA-256](https://github.com/KanuToCL/sidejam/releases/download/v0.2.0/Sidejam-0.2.0-windows-x64.zip.sha256) · [Release notes](https://github.com/KanuToCL/sidejam/releases/tag/v0.2.0)

A standalone Windows instrument by [Sergio Peña Valjalo](https://www.linkedin.com/in/sergio-pena-a8108684/). No DAW, account or cloud inference required. The Windows ZIP includes the compiled engine and effects. Setup downloads the model separately.

[Get started](#get-started-on-windows) · [Play live](#play-live) · [Metronome](#keep-the-beat) · [Shape the sound](#shape-the-sound) · [Run on a DGX Spark](docs/REMOTE.md) · [Build from source](#build-from-source)

## Hear what it adds

Four chords, eight seconds, no microphone. Compare the original with the accompaniment, then listen to the generated part on its own.

[**01  Chords alone**](https://raw.githubusercontent.com/KanuToCL/sidejam/v0.1.0/Chords.wav) · [**02  Full mix**](https://raw.githubusercontent.com/KanuToCL/sidejam/v0.1.0/docs/demo-mix.wav) · [**03  Bass + drums alone**](https://raw.githubusercontent.com/KanuToCL/sidejam/v0.1.0/docs/demo-part.wav)

*48 kHz WAV files. Your browser may download them.*

The input is a synthesized Am7 → Fmaj7 → G7 → E7 progression. The other two files came from one local Q8 render with **Bass + Drums** and the prompt *“warm jazz funk, syncopated electric bass and tight acoustic drums.”* Try the same idea in **Takes → Demo**, then change just the style. Each new take gets a fresh seed.

## Three ways to play

| Start with | Try this |
| --- | --- |
| **A live instrument** | Leave **Bass** and **Drums** lit, choose a feel and play a progression. Change the rhythm halfway through and listen for the response. |
| **A loop and a mic** | Load the included [100 BPM bass loop](Bass%20-%20100%20BPM.wav), select **Drums** alone and play over it. You hear the loop and the generated return; the model hears both the loop and your playing. |
| **An idea for a track** | In **Takes**, record a phrase, open a WAV or start from text. Switch between **Mix** and **Part only**. Drag the generated WAV from the takes folder into your DAW. |

The role pads steer a single generated part, not a stem separator. Combine **Bass**, **Drums** and **Other**, or clear all three to let the model choose. If you want an isolated drum idea, ask for drums alone.

## Get started on Windows

The [Windows ZIP](https://github.com/KanuToCL/sidejam/releases/tag/v0.2.0) is built for **GeForce RTX 30, 40 and 50 series** GPUs. Tested on Windows 11 with an RTX 5070 (12 GB). See [requirements and verification](docs/WINDOWS.md) for CPU, driver, runtime and disk space details. No compiler or Python installation needed.

1. Download **Sidejam-0.2.0-windows-x64.zip** from the release. Extract the whole folder somewhere writable. Avoid GitHub's automatic “Source code” downloads unless you're building from source.
2. Double-click **setup.cmd**. Review the [model terms](https://huggingface.co/google/magenta-realtime-3#terms-of-use) and press **Y** to install the private environment and the **3.59 GB** Q8 model.
3. Double-click **start.cmd**. Plug in headphones, lower the volume and select your output in the footer. For a first listen without opening the mic, try **Takes → Demo → Render take → Listen**.

Once installed, local sessions work offline. For FP16, your own GGUF or upgrading an existing copy, see the [Windows guide](docs/WINDOWS.md).

### Build from source

Prefer to compile for your own GPU? You'll need Python 3.11 x64, the NVIDIA CUDA Toolkit, Edge WebView2, Git, CMake, Ninja and Visual Studio 2022 Build Tools with **Desktop development with C++**. See the [build guide](docs/BUILD.md) for the tested versions and compiler setup.

1. Review the [model terms](https://huggingface.co/google/magenta-realtime-3#terms-of-use). Open PowerShell in a short, writable path.
2. Clone and build the app:

   ```powershell
   git clone https://github.com/KanuToCL/sidejam.git
   cd sidejam
   .\setup.cmd
   ```

   Setup creates an isolated Python environment, builds the pinned CUDA engine and native effects, then downloads and verifies the **3.59 GB** Q8 model. The first compilation takes several minutes. Allow additional space for the toolchain and build files.
3. Run **`.\start.cmd`**. For a first listen without opening the microphone, select a headphone output in the footer, then **Takes → Demo → Render take → Listen**. Start at low volume.

Once installed, local sessions work offline. To use your own compatible model instead, run `.\setup.cmd init` in step 2 and place the file in `Models\`.

## Play live

1. **Route your audio.** Click the gear or the footer. Select a WASAPI input and output with matching sample rates. Start at 48 kHz. Sidejam listens to the **left input channel** and lets you pick an output pair on multichannel devices.
2. **Choose a feel.** Write your own prompt or search 64 presets. **Short** keeps the genre, **Detailed** adds arrangement and texture, and **Vary** stays in the same style. The dice explore 512 curated combinations. Undo brings back the previous idea.
3. **Choose what to play against.** Select **Mic**, or drop a mono or stereo WAV onto the deck for **Mic + loop**. Trim loops to whole bars first. Start with **240 ms** on the buffer knob.
4. **Hit Start live** and play when the display reads **Live**. Balance **Input**, **Loop** and **Jam** as you go. Press **Space** to stop. Stop before changing styles, roles, routing or weights.

**Plugged in a new mic?** While idle, Sidejam checks for added and removed devices every two seconds. Open **Audio & engine** for a fresh scan or click **Refresh devices**. Your chosen microphone and output pair stay selected if still available. If one disappears, choose its replacement. A session in progress won't be rerouted.

**Can't hear yourself?** The mic feeds the model, but software monitoring starts off. Use direct monitoring on your interface for the shortest path. To hear the processed mic through Sidejam instead, put on headphones and choose **FX → Mic return → Mic monitor**. Avoid doubling the direct monitor or feeding the output back into the input.

**Why are the lines moving before I play?** The ribbon drifts gently when idle. It doesn't open the microphone. Watch the **Input** and **Jam** meters for actual levels. Windows' reduced-motion setting turns off the idle animation.

## Keep the beat

![Sidejam playback metronome at 100 BPM with an accented 4/4 woodblock click and a separate level fader](docs/metronome.png)

The band can adapt while your click stays steady. Try the included **Bass - 100 BPM.wav** loop: set the tempo to **100**, turn on the metronome next to **Start live**, and start playing. The first click lands on the first audio block.

- **M** toggles the click. **T** or **Tap** sets the tempo from your taps. Click the **BPM** display to type a tempo from 30 to 300 BPM, or scroll over it. Hold Shift while scrolling for 0.1 BPM adjustments.
- **Click level** is independent of Input, Loop and Jam. It starts at −18 dB. Pull the fader all the way left for a silent visual pulse, or double-click to return to −18 dB.
- Pick 1–12 beats per bar, a beat unit, one to four clicks per beat, downbeat accent and a woodblock, click or beep sound. BPM counts the selected beat unit: 6/8 at 120 BPM plays six eighth-note beats per bar, two beats per second.
- **Beat 1 now** starts a fresh bar on the next playback block. It doesn't rewind your loop, stretch a WAV or force the model to follow the tempo.

The metronome starts off. It runs on the Windows output clock in **Live**, **Mic + loop** and **Takes → Listen**, even when a model frame runs late. It mixes in after effects, so no click reaches the model digitally, appears in the meters or gets printed to a saved take. Use headphones to prevent acoustic bleed into your mic.

## Shape the sound

![Sidejam's independent Jam and Mic return FX racks with EQ, ping-pong delay and plate reverb](docs/fx.png)

Keep the drums close and dry while your vocal sits in a long plate. Or tap a ping-pong delay onto the generated part and leave the mic untouched. **Jam** and **Mic return** have independent racks:

- **Parametric EQ** — a sweepable bell with ±12 dB gain and adjustable Q.
- **Delay** — stereo or ping-pong, with tap tempo, feedback and wet mix.
- **Reverb** — algorithmic Room or Plate, with adjustable decay and mix.

The [C++ effects](dsp/README.md) run on the Windows CPU **after** inference. The model never hears your software effects. The loop plays dry. In Takes, the Jam rack processes whichever file you're auditioning, without changing the saved WAV.

## Keep the takes you like

**Mic** and **Text** use the duration selector. **Demo** and **WAV** follow the source length. Each render goes into a new folder under `Takes\`: **Part.wav** is the generated audio; audio-conditioned takes also include **Input.wav** and **Mix.wav**. Live mode doesn't automatically record a session.

## Switch models or move the GPU

Click the model badge to switch between trusted, self-contained **audio.cpp MRT3 GGUF** packages. A file dropped from Explorer is available for that session. Put it in `Models\` and click **Rescan** to keep it in the library. Raw checkpoints, unrelated GGUFs and older Magenta models aren't interchangeable.

| Package | Download | How to get it |
| --- | ---: | --- |
| Q8_0 | 3.59 GB | Included in the default setup download |
| FP16 | 5.72 GB | `.\.venv\Scripts\python.exe scripts\prepare.py f16` |

Both downloads are pinned and [SHA-256 checked](scripts/prepare.py). File sizes aren't VRAM requirements. A catalog check verifies the package layout; the engine makes the final compatibility check.

**Have a DGX Spark?** Keep the interface and effects on Windows and [send Live inference to a GB10 over SSH](docs/REMOTE.md). This is opt-in. The chosen host receives the prompt, generation settings and live mic/loop audio. The same weights must already be on both machines. Takes always render on the local Windows GPU.

## Timing, honestly

Sidejam exchanges 40 ms frames. In one RTX 5070 Q8 test, 200 consecutive frames of the supplied chords averaged **16.9 ms per exchange** (95th percentile **18.5 ms**). That's the time to send a frame and get audio back from the running engine, **not** mic-to-headphones latency. It excludes model loading and sound-device buffering.

MRT3's 320 ms prediction offset is a training target, not a latency promise. The buffer knob schedules playback in 40 ms steps. If the band sounds early, raise it one step; if late, try lowering it. If missed frames climb, close other GPU-heavy apps, try Q8 or switch from SSH to local CUDA.

## Troubleshooting and contributing

- **No sound:** check your output pair and interface mixer. If a webcam uses 48 kHz but your output uses 44.1 kHz, choose a matching output or set both devices to the same supported rate in Windows or the interface control panel. Stop playback and click **Refresh devices**.
- **Engine won't start:** check [the build guide](docs/BUILD.md), the model badge and `engine.log`. Launch with `.\.venv\Scripts\python.exe instrument.py` for console diagnostics.
- **Sharing a bug report:** include the app version, GPU, sample rate, model and steps to reproduce. Prompts are passed as process arguments; logs may contain paths or prompts. Redact personal details and keep private recordings out of issues.
- **Testing a change:** after building, run `.\.venv\Scripts\python.exe -m unittest discover -s tests`. The tests don't require a microphone or model download.

## Credits and licensing

Sidejam is an independent project by [Sergio Peña Valjalo](https://www.linkedin.com/in/sergio-pena-a8108684/), licensed under [Apache-2.0](LICENSE). Built with [Google Magenta RealTime 3](https://huggingface.co/google/magenta-realtime-3), [audio.cpp](https://github.com/0xShug0/audio.cpp) and [community GGUF conversions](https://huggingface.co/audio-cpp/Magenta-RealTime-3-GGUF). Google and the upstream projects do not sponsor or endorse Sidejam.

The weights are **not included**. They have their own [CC BY 4.0 license](https://creativecommons.org/licenses/by/4.0/) and [usage terms](https://huggingface.co/google/magenta-realtime-3#terms-of-use). See [NOTICE](NOTICE) for upstream credits, changes and font licenses.
