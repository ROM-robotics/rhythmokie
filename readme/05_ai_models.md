# Rhythmokie AI models

## UVR6 inference

Rhythmokie calls the headless inference/CLI from the official
[Anjok07/ultimatevocalremovergui](https://github.com/Anjok07/ultimatevocalremovergui)
repository. It does not launch or embed the UVR desktop GUI. The source is pinned to commit
`d086c9dc388dc563a7555ce1f46a1dbefa44c3d7` and is MIT-licensed. UVR's third-party notices
are shipped with the packaged application. Rhythmokie is an independent project and is not an
official UVR product or affiliated with its developers.

## Bundled model weights

The default multi-track preset uses the XLANCE MSR models from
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

Weights total approximately **1.64 GB**. UVR's model catalog also includes models whose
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

## Runtime and build dependencies

| Component | Version / source | Use |
|---|---|---|
| Python | 3.11–3.12 | UVR6 runtime |
| UVR6 | upstream git commit above (`uvr6` package) | VR/MDX/Roformer/Demucs inference code and model metadata |
| PyTorch | 2.9.1+cu128 | NVIDIA CUDA inference, CPU fallback |
| Torchaudio | 2.9.1+cu128 | PyTorch audio support |
| ONNX Runtime | `onnxruntime>=1.17` | UVR inference dependencies |
| Demucs | 4.0.1 | Compatibility for older libraries and existing jobs |
| librosa | `>=0.10.2,<0.12` | Chord/key/BPM analysis |
| PySide6 | `>=6.7,<7` | Desktop UI and playback |

The Linux and Windows builders pin Torch/Torchaudio 2.9.1 CUDA 12.8 wheels and bundle their
CUDA runtime dependencies with the eight UVR model files. The same CUDA-enabled wheels also run
on CPU-only machines: Auto selects NVIDIA CUDA when available and otherwise falls back to CPU.
GPU use requires a compatible installed NVIDIA driver; a separate CUDA Toolkit is not required.
NVIDIA runtime license files are included under the application's third-party licenses.
Both packaged apps can separate offline without downloading model weights. A source installation
downloads the same verified weights to the user's app-data model cache on its first separation.
Audio, lyrics, chords and generated stems remain in the user's song library and are never copied
into the builder image.

## References and notices

- UVR6 source/license/notices: `UVR6-LICENSE.txt` and `UVR6-THIRD-PARTY-NOTICES.md` in the
  app's model resources.
- XLANCE MSR model license: `XLANCE-MSR-LICENSE.txt` beside the bundled model weights.
- Exact model URLs, upstream revisions, declared license and hashes:
  `src/rhythmokie/resources/uvr_models.json`.
