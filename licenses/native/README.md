# Sidejam 0.1.1 — native engine notices

`audiocpp_cli.exe` is built from [audio.cpp at f79bb2c](https://github.com/0xShug0/audio.cpp/tree/f79bb2c67db7df83a09e56de37e550249d93c16b),
Copyright 2026 ShugoAI LLC, [Apache License 2.0](audio.cpp.txt). Sidejam
modifies `src/models/magenta_realtime_3/session.cpp` to add opt-in live PCM
streaming over standard input and output. See `pipe.patch` in the Sidejam source.

The following notices cover third-party source compiled for the Windows
MRT3 build, including common engine code. They do not license model weights,
separately installed dependencies, or the Windows and NVIDIA toolchains.

| Component | License and notices |
| --- | --- |
| ggml CPU/CUDA and [llama.cpp tokenizer code](https://github.com/ggml-org/llama.cpp/blob/master/LICENSE) | [MIT](ggml.txt) |
| ggml CPU kernels: llamafile, [Arm optimized routines](https://github.com/ARM-software/optimized-routines/blob/master/LICENSE), [VibeASR.cpp](https://github.com/microsoft/VibeASR.cpp/blob/main/LICENSE) | [llamafile MIT](llamafile.txt), [Arm MIT option](arm-routines.txt), [Microsoft MIT](vibeasr.txt) |
| [YaRN](https://github.com/jquesnelle/yarn/blob/master/LICENSE) and stb_image | [MIT](yarn.txt), [MIT option](stb-image.txt) |
| cJSON, LibYAML | [MIT](cJSON.txt), [MIT](libyaml.txt) |
| SentencePiece and Abseil code | [Apache 2.0](sentencepiece.txt), [Apache 2.0](abseil.txt) |
| SentencePiece dependencies: Protocol Buffers Lite and Darts-clone | [BSD 3-Clause](protobuf-lite.txt), [BSD 3-Clause](darts-clone.txt) |
| Speech FFT and framing adapted from [transcribe.cpp](https://github.com/handy-computer/transcribe.cpp/tree/c87109304c42707867f926fb7b9c378d9f46df8a) | [BSD 3-Clause](speech-fft.txt), [MIT](transcribe.cpp.txt) |
| utf8proc, including data derived from modified Unicode data files | [MIT and Unicode terms](utf8proc.md) |
| Hindi normalization data, CLDR 48 | [Unicode License v3](unicode-cldr48.txt); audio.cpp also cites [Unicode-DFS-2016](unicode-dfs-2016.txt) |

## Additional attributions

- SentencePiece: Copyright 2016, 2018 Google Inc. Abseil portions:
  Copyright 2017 The Abseil Authors; Copyright 2016 Google Inc.
- Protocol Buffers Lite: Copyright (c) 2006, Google Inc. Copyright 2008,
  2012, 2014 Google Inc. All rights reserved.
- utf8proc: Copyright (c) 2014–2021 Steven G. Johnson, Jiahao Chen, Peter
  Colberg, Tony Kelman, Scott P. Jones, and other contributors.
  Copyright (c) 2009 Public Software Group e. V., Berlin, Germany.
- CLDR 48 Hindi spellout-cardinal: Copyright 1991–2025 Unicode, Inc.
  [Upstream CLDR 48 license](https://github.com/unicode-org/cldr/blob/release-48/LICENSE);
  [SPDX text cited by the audio.cpp source](https://spdx.org/licenses/Unicode-DFS-2016.html).

The following portions are distributed under the [Apache License 2.0](audio.cpp.txt):

- ggml CUDA attention kernels: Copyright (c) 2024 by SageAttention team.
  Portions adapted from FlashInfer, Copyright (c) 2023 by FlashInfer team.
  Reduction helpers adapted from FasterTransformer: Copyright (c) 2023,
  The vLLM team. Copyright (c) 2020–2023, NVIDIA CORPORATION. All rights
  reserved. Modifications copyright (c) 2024 by SageAttention team.
- Anchored CTC search adapted from NVIDIA/NeMo-Speech.cpp, revision 66d50d91.
  Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
- Common text normalization includes a port of the OpenMOSS-Team
  MOSS-TTS-v1.5 robust normalizer. No MOSS model is included.
