# Run Live on a DGX Spark

Keep the audio interface, clock, monitor mix and effects on Windows. Move just
the **Live** model to an NVIDIA GB10 on your LAN. **Takes** always uses the
Windows GPU. Local CUDA is the default; no SSH connection is needed for it.

**What travels:** The selected host receives the style prompt, generation
settings and dry mic audio mixed with any backing loop. It returns stereo
audio. Sidejam uses an encrypted OpenSSH session, not a separate audio server
or Dante endpoint. Use a host you trust: prompts can appear in its process
list, and its administrator can access the audio. Prefer wired Ethernet.

## 1. Build on the Spark

Finish [Windows setup](../README.md) first. On the Spark, use Linux ARM64
with a working NVIDIA driver, CUDA Toolkit 13 (13.0 on the reference GB10),
a C++17 toolchain, Git and CMake 3.24+. In Bash, start with a **new** `~/mrt3-local`
directory. If it already exists, inspect it rather than overwriting it.

```bash
(
set -e
export PATH="/usr/local/cuda/bin:$PATH"
nvidia-smi
nvcc --version
mkdir ~/mrt3-local
cd ~/mrt3-local
mkdir Models
git clone --depth 1 https://github.com/KanuToCL/sidejam.git sidejam
pin=f79bb2c67db7df83a09e56de37e550249d93c16b
git init -q src
git -C src fetch --depth 1 https://github.com/0xShug0/audio.cpp.git "$pin"
git -C src checkout --detach "$pin"
git -C src apply ../sidejam/pipe.patch
cmake -S src -B build -DCMAKE_BUILD_TYPE=Release \
  -DENGINE_ENABLE_CUDA=ON -DCMAKE_CUDA_ARCHITECTURES=121-real \
  -DAUDIOCPP_MODEL_SET=custom -DAUDIOCPP_MODELS=magenta_realtime_3 \
  -DAUDIOCPP_DEPLOYMENT_BUILD=ON -DAUDIOCPP_BUILD_NATIVE_MODEL_MANAGER=OFF \
  -DENGINE_ENABLE_CPU_ALL_VARIANTS=OFF -DENGINE_ENABLE_VULKAN=OFF
cmake --build build --target audiocpp_cli -j 8
ln -s build/bin/audiocpp_cli audiocpp_cli
./audiocpp_cli --version
)
```

The [patch](../pipe.patch) adds the required streaming handshake. The stock
CLI cannot substitute for this build. Keep the build directory in place.

## 2. Connect and copy the model

Configure a Windows OpenSSH alias such as `spark` in `~/.ssh/config` with
your host, user and key. Connect once with `ssh spark`, verify the host key
fingerprint against the Spark and exit. Sidejam requires noninteractive
authentication and a known host key; load your key into an agent if needed.
From the Windows checkout in PowerShell, check access and copy the local
initialization WAV and default Q8 model:

```powershell
ssh -T -o BatchMode=yes -o StrictHostKeyChecking=yes spark 'cd ~/mrt3-local && ./audiocpp_cli --version'
scp .\engine\init.wav .\engine\mrt3.gguf spark:mrt3-local/
```

For any other model, including FP16, copy the selected GGUF to
`~/mrt3-local/Models/` with the **same filename**. Keep the local copy, too.
Sidejam checks file size and SHA-256 on both machines at startup, which can
take a moment. It never uploads weights or switches models automatically.

## 3. Start a session

From the same Windows checkout, launch a new instance in PowerShell:

```powershell
$env:MRT3_SSH_HOST = 'spark'
.\.venv\Scripts\python.exe instrument.py
```

In **Live**, click **Local CUDA** in the footer and change **Live processor**
to **Remote SSH**. Connect headphones, select your input and output, then
choose **Start live**. Stop before changing processors. The environment
setting applies only to this shell and its child processes.

If startup fails, check `engine.log` on Windows and repeat the SSH version
check above. Keep noninteractive shell startup quiet: stdout carries binary
audio. Each 40 ms block sends 1,920 mono float32 samples at 48 kHz and
receives 1,920 stereo frames. If missed blocks accumulate, try a wired
connection or switch back to local inference.
