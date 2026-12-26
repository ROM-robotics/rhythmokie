"""Real smoke test with synthetic stereo input; downloads needed model weights first."""

import os
import tempfile
from pathlib import Path

import numpy as np
import soundfile as sf

from rhythmokie.engine.pipeline import run

with tempfile.TemporaryDirectory(prefix="rhythmokie-smoke-") as temporary:
    root = Path(temporary)
    # Spleeter weights use the app model cache; legacy actions use the PyTorch cache.
    print(
        "Model caches:",
        os.environ.get("RHYTHMOKIE_SPLEETER_MODELS", "default Spleeter cache"),
        os.environ.get("TORCH_HOME", "default PyTorch cache"),
    )
    sr = 44100
    time = np.arange(sr * 2) / sr
    audio = 0.1 * np.sin(2 * np.pi * 220 * time) + 0.05 * np.sin(2 * np.pi * 330 * time)
    source = root / "input.wav"
    sf.write(source, np.column_stack((audio, audio)), sr)
    for action in ("no_vocals", "analyze", "practice"):
        result = run(source, root / "output", root / "cache", action, device="cpu", report=print)
        info = sf.info(result["audio"])
        assert info.frames == len(time), info
        assert info.channels == 2 and info.samplerate == sr, info
        assert np.isfinite(sf.read(result["audio"])[0]).all()
        print(action, "OK", result.get("analysis", {}).get("key", ""))
print("Real model smoke test passed.")
