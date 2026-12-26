# Rhythmokie AI models

Rhythmokie ships two local separation backends. The default is the low-spec, CPU-only
**Spleeter 2stems** vocal remover. The optional **UVR6 XLANCE MSR** models add 8-stem
multi-track and vocals-only separation on NVIDIA CUDA GPUs. Audio never leaves the computer.

## Default Spleeter 2stems (CPU)

The default **Spleeter 2stems** mode removes vocals and writes only two stems:
`vocals` and `instrumental`. It runs on CPU through ONNX Runtime and does not require
TensorFlow, the Spleeter Python package, or a GPU.

The two ONNX graphs (`vocals.onnx` and `accompaniment.onnx`) are the converted models from
[csukuangfj/sherpa-onnx-spleeter-2stems](https://huggingface.co/csukuangfj/sherpa-onnx-spleeter-2stems),
pinned to revision `7001ba316a615cacddb3f9ef3ec416661a277e26`. They implement upstream
[Spleeter](https://github.com/deezer/spleeter) `v1.4.0` 2-stem separation and follow its
MIT license. The pinned model files and license total approximately **78.6 MB** and are
SHA-256 verified during the builder image build.

Rhythmokie implements Spleeter's stereo 44.1 kHz STFT/ISTFT pipeline directly with NumPy:
4096-sample periodic Hann window, 1024-sample hop, end-padded frames cropped back to the
source length, first 1024 frequency bins, 512-frame model splits, and `2/3` window
compensation. The combined vocal mask uses Spleeter's separation exponent `2`;
`instrumental` is the source mix minus the estimated vocals, so the two stems reconstruct
the original mix.

The pinned URLs, revision, license and hashes live in
`src/rhythmokie/resources/spleeter_models.json`. Source installs download the verified
weights into the per-user model cache on first use (override with
`RHYTHMOKIE_SPLEETER_MODELS`). Packaged Linux and Windows applications bundle the weights
and work offline.

## Optional XLANCE MSR multi-track models (CUDA required)

Rhythmokie calls the headless inference/CLI from the official
[Anjok07/ultimatevocalremovergui](https://github.com/Anjok07/ultimatevocalremovergui)
repository for the XLANCE modes. It does not launch or embed the UVR desktop GUI. The source
is pinned to commit `d086c9dc388dc563a7555ce1f46a1dbefa44c3d7` and is MIT-licensed. UVR's
third-party notices are shipped with the packaged application. Rhythmokie is an independent
project and is not an official UVR product or affiliated with its developers.

The multi-track XLANCE MSR models come from
[chenxie95/xlance-msr-ckpt](https://huggingface.co/chenxie95/xlance-msr-ckpt), pinned to
revision `c275b1fda995b98fc061ce571327f91b2ca666a2`. The upstream UVR6 catalog declares these
weights MIT-licensed; the model license is included in the app. Each downloaded weight is
SHA-256 verified during the builder image build.

| UI track | UVR6 model | Weight file | Size |
|---|---|---|---:|
| Vocals | xlance MSR Vocals | `xlance_vox_mss.ckpt` | ~204 MB |
| Guitar | xlance MSR Guitar | `xlance_gtr_mss.ckpt` | ~204 MB |
| Keys / piano | xlance MSR Keys | `xlance_key_mss.ckpt` | ~204 MB |
| Synth | xlance MSR Synthesizer | `xlance_syn_mss.ckpt` | ~204 MB |
| Bass | xlance MSR Bass | `xlance_bass_mss.ckpt` | ~204 MB |
| Drums | xlance MSR Drums | `xlance_drums_mss.ckpt` | ~204 MB |
| Percussion | xlance MSR Percussion | `xlance_perc_mss.ckpt` | ~204 MB |
| Orchestra | xlance MSR Orchestra | `xlance_orch_mss.ckpt` | ~204 MB |

These weights total approximately **1.64 GB**. UVR's model catalog also includes models whose
license is non-commercial, unknown, or not explicitly declared. Those are deliberately not
bundled. Additions must have a checked redistribution license, attribution, source revision,
and SHA-256 entry in `src/rhythmokie/resources/uvr_models.json`.

The eight target models run one after another for each song. `Other / Remainder` is computed by
subtracting the selected target estimates from the original audio, so enabling all tracks
reconstructs the original mix mathematically. As with all source-separation estimates, individual
parts can contain leakage or overlap; this is not guaranteed studio multitrack audio.

The Studio model selector offers both the full 8-model multi-track run and a vocals-only run.
Vocals-only runs just the vocals checkpoint; `Instrumental` is calculated as the original mix
minus the estimated vocals, so no additional checkpoint is needed.

Both XLANCE model modes require an NVIDIA CUDA GPU. The device selector is locked to CUDA for
these modes, CPU selection is ignored with a clear message, and CUDA being unavailable stops
with this exact error and no CPU fallback:

```text
XLANCE MSR requires an NVIDIA CUDA GPU, but CUDA is unavailable. Choose Spleeter 2stems for CPU-only computers.
```

Use Spleeter 2stems on CPU-only computers.

## Runtime and build dependencies

| Component | Version / source | Use |
|---|---|---|
| Python | 3.11–3.12 | Desktop app runtime |
| ONNX Runtime | `onnxruntime>=1.17` | Default Spleeter 2stems CPU inference |
| NumPy | `>=1.26,<3` | Spleeter STFT/ISTFT and audio processing |
| SoundFile | `>=0.12,<0.14` | Float WAV stem read/write |
| UVR6 | upstream git commit above (`uvr6` package) | Optional XLANCE VR/MDX/Roformer inference and model metadata |
| PyTorch | 2.9.1+cu128 | Optional XLANCE NVIDIA CUDA inference (required, no CPU fallback) |
| Torchaudio | 2.9.1+cu128 | PyTorch audio support for XLANCE |
| librosa | `>=0.10.2,<0.12` | Chord/key/BPM analysis |
| PySide6 | `>=6.7,<7` | Desktop UI and playback |

The Linux and Windows builders pin Torch/Torchaudio 2.9.1 CUDA 12.8 wheels. XLANCE requires
a compatible installed NVIDIA driver; a separate CUDA Toolkit is not required. Spleeter
2stems remains CPU-only and does not use the CUDA runtime. NVIDIA runtime license files are
included under the application's third-party licenses.

The base Linux AppImage includes the Spleeter CPU weights (~78.6 MB) but not the XLANCE GPU
models or CUDA runtime wheels. Support tab downloads the OS-specific GPU Support Pack
(8 XLANCE models ~1.64 GB + CUDA wheels, ZIP ~4.77 GB) and verifies the ZIP and per-file
checksums before enabling XLANCE GPU modes. NVIDIA GPU/driver (`nvidia-smi -L`) must also be
present; the status is evaluated at runtime, and the pack can still be downloaded and
checksum-verified on a computer without a GPU. Windows 11 GPU Support Pack contains install
instructions only because the Windows portable ZIP already bundles the XLANCE weights and
CUDA runtime. A source installation downloads only the verified weights needed for the
selected model to the user's app-data model cache on its first separation
(`RHYTHMOKIE_SPLEETER_MODELS` and `RHYTHMOKIE_UVR_MODELS` override the cache locations).
Audio, lyrics, chords and generated stems remain in the user's song library and are never
copied into the builder image. See [Support tab & GPU Support Pack](10_support_gpu_pack.md)
for the complete download, verification, storage and pack-build guide.

## References and notices

- Spleeter 2stems converted models: `SPLEETER-LICENSE.txt` beside the bundled model weights.
- Spleeter upstream license and notices: [deezer/spleeter](https://github.com/deezer/spleeter).
- UVR6 source/license/notices: `UVR6-LICENSE.txt` and `UVR6-THIRD-PARTY-NOTICES.md` in the
  app's UVR model resources.
- XLANCE MSR model license: `XLANCE-MSR-LICENSE.txt` beside the bundled XLANCE weights.
- Exact model URLs, upstream revisions, declared license and hashes:
  `src/rhythmokie/resources/spleeter_models.json` and
  `src/rhythmokie/resources/uvr_models.json`.
- GPU Support Pack metadata and runtime download/verification: `src/rhythmokie/support.py`,
  `src/rhythmokie/resources/gpu_support.json`, and
  [10_support_gpu_pack.md](10_support_gpu_pack.md).
