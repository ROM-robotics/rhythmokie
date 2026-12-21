FROM ubuntu:22.04

ARG DEBIAN_FRONTEND=noninteractive
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        python3 python3-venv python3-dev python3-pip build-essential \
        ca-certificates curl file patchelf binutils ffmpeg \
        libgl1 libegl1 libopengl0 libdbus-1-3 libpulse0 libasound2 \
        libxkbcommon0 libxkbcommon-x11-0 libxcb-cursor0 libxcb-icccm4 \
        libxcb-image0 libxcb-keysyms1 libxcb-render-util0 libxcb-xinerama0 \
        libxcb-randr0 libxcb-shape0 libxcb-xfixes0 libxcb-sync1 \
        fontconfig fonts-sil-padauk \
    && rm -rf /var/lib/apt/lists/*

RUN useradd --create-home --uid 1000 builder \
    && mkdir -p /workspace /build /downloads /opt/rhythmokie-assets \
    && chown builder:builder /build /downloads

# Copy only application code and build helpers: no library, lyrics/chords, or user cache.
COPY pyproject.toml README.md LICENSE /opt/rhythmokie/
COPY src/rhythmokie /opt/rhythmokie/src/rhythmokie
COPY .rom_docker/requirements-build.txt .rom_docker/constraints-cpu.txt \
    .rom_docker/models.json .rom_docker/prepare_models.py /opt/rhythmokie/.rom_docker/

RUN python3 -m venv /opt/venv
ENV VIRTUAL_ENV=/opt/venv \
    PATH="/opt/venv/bin:${PATH}" \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    QT_QPA_PLATFORM=offscreen
RUN python -m pip install --upgrade -r /opt/rhythmokie/.rom_docker/requirements-build.txt \
    && python -m pip install --index-url https://download.pytorch.org/whl/cpu \
        -r /opt/rhythmokie/.rom_docker/constraints-cpu.txt \
    && python -m pip install --no-build-isolation \
        --constraint /opt/rhythmokie/.rom_docker/constraints-cpu.txt \
        '/opt/rhythmokie[separation,speech]' \
    && python -m pip check \
    && python -m pip freeze --all > /opt/venv/installed-packages.txt

# Keep completed models cached even when a later tool download needs retrying.
RUN python /opt/rhythmokie/.rom_docker/prepare_models.py \
    --source /opt/rhythmokie --models /opt/rhythmokie-assets/models

# Tool helper changes and failed tool downloads do not invalidate the model layer.
COPY .rom_docker/build_tools.py .rom_docker/artifacts.py .rom_docker/check_models.py \
    /opt/rhythmokie/.rom_docker/
RUN python /opt/rhythmokie/.rom_docker/build_tools.py \
    --output /opt/rhythmokie-assets/tools --tool appimagetool-x86_64.AppImage
RUN python /opt/rhythmokie/.rom_docker/build_tools.py \
    --output /opt/rhythmokie-assets/tools --tool runtime-x86_64
RUN python /opt/rhythmokie/.rom_docker/artifacts.py record \
    --source /opt/rhythmokie --image-assets /opt/rhythmokie-assets

ENV TORCH_HOME=/opt/rhythmokie-assets/models/torch \
    HF_HOME=/opt/rhythmokie-assets/models/huggingface \
    HF_HUB_OFFLINE=1 \
    RHYTHMOKIE_WHISPER_MODEL_PATH=/opt/rhythmokie-assets/models/whisper-small \
    PIP_CACHE_DIR=/downloads/pip \
    XDG_CACHE_HOME=/downloads/xdg \
    PYINSTALLER_CONFIG_DIR=/downloads/pyinstaller \
    PYTHONPATH=/workspace/src
RUN python /opt/rhythmokie/.rom_docker/check_models.py \
    --source /opt/rhythmokie --models /opt/rhythmokie-assets/models

WORKDIR /workspace
USER builder
CMD ["bash", "/workspace/.rom_docker/build_app.sh", "appimage"]
