# syntax=docker/dockerfile:1.7
FROM ubuntu:22.04

ARG DEBIAN_FRONTEND=noninteractive
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        build-essential libssl-dev zlib1g-dev libbz2-dev libreadline-dev \
        libsqlite3-dev libffi-dev liblzma-dev libncursesw5-dev libgdbm-dev xz-utils \
        libnss3-dev uuid-dev \
        ca-certificates curl file git patchelf binutils ffmpeg \
        libgl1 libegl1 libopengl0 libdbus-1-3 libpulse0 libasound2 \
        libxkbcommon0 libxkbcommon-x11-0 libxcb-cursor0 libxcb-icccm4 \
        libxcb-image0 libxcb-keysyms1 libxcb-render-util0 libxcb-xinerama0 \
        libxcb-randr0 libxcb-shape0 libxcb-xfixes0 libxcb-sync1 \
        fontconfig fonts-sil-padauk \
    && rm -rf /var/lib/apt/lists/*

# UVR6 requires Python 3.11+. Build the official security-patched source release
# instead of relying on an external PPA/Launchpad API at image-build time.
ARG PYTHON_VERSION=3.11.18
ARG PYTHON_SHA256=9120e0a653868f6e3698d36cdd99e5a58903ec9469e448f21d98f7b16d8fa290
RUN curl -fsSLo /tmp/Python.tar.xz \
        "https://www.python.org/ftp/python/${PYTHON_VERSION}/Python-${PYTHON_VERSION}.tar.xz" \
    && echo "${PYTHON_SHA256}  /tmp/Python.tar.xz" | sha256sum -c - \
    && mkdir -p /tmp/python-src \
    && tar -xJf /tmp/Python.tar.xz -C /tmp/python-src --strip-components=1 \
    && cd /tmp/python-src \
    && ./configure --prefix=/opt/python3.11 --enable-shared --with-ensurepip=install \
    && make -j2 \
    && make altinstall \
    && echo '/opt/python3.11/lib' > /etc/ld.so.conf.d/python3.11.conf \
    && ldconfig \
    && rm -rf /tmp/python-src /tmp/Python.tar.xz

RUN useradd --create-home --uid 1000 builder \
    && mkdir -p /workspace /build /downloads /opt/rhythmokie-assets \
    && chown builder:builder /build /downloads

# Copy only application code and build helpers: no library, lyrics/chords, or user cache.
COPY pyproject.toml README.md LICENSE /opt/rhythmokie/
COPY src/rhythmokie /opt/rhythmokie/src/rhythmokie
COPY .rom_docker/requirements-build.txt .rom_docker/constraints-cuda.txt \
    .rom_docker/models.json .rom_docker/prepare_models.py \
    .rom_docker/prepare_uvr_assets.py .rom_docker/prepare_spleeter_assets.py \
    .rom_docker/install_torch.py \
    /opt/rhythmokie/.rom_docker/

RUN /opt/python3.11/bin/python3.11 -m venv /opt/venv
ENV VIRTUAL_ENV=/opt/venv \
    PATH="/opt/venv/bin:${PATH}" \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    QT_QPA_PLATFORM=offscreen
RUN python -m pip install --no-cache-dir --upgrade \
    -r /opt/rhythmokie/.rom_docker/requirements-build.txt
# Reuse verified CUDA wheels cached in the repo instead of downloading every build.
RUN --mount=type=bind,source=.rom_docker/torch-wheels/ubuntu22,target=/torch-wheels-cache,readonly \
    mkdir -p /tmp/torch-wheels \
    && cp -a /torch-wheels-cache/. /tmp/torch-wheels/ \
    && python /opt/rhythmokie/.rom_docker/install_torch.py \
        --cache /tmp/torch-wheels \
    && rm -rf /tmp/torch-wheels
RUN python -m pip install --no-cache-dir --no-build-isolation \
        --constraint /opt/rhythmokie/.rom_docker/constraints-cuda.txt \
        '/opt/rhythmokie[separation]' \
    && python -m pip check \
    && python -m pip freeze --all > /opt/venv/installed-packages.txt

# WiFi stream/QR use Python stdlib and existing PySide6 modules (no extra packages).

# BuildKit cache retains verified Spleeter and UVR model files across interrupted builds.
RUN --mount=type=cache,id=rhythmokie-ai-models,target=/downloads/ai-models-cache \
    python /opt/rhythmokie/.rom_docker/prepare_models.py \
        --source /opt/rhythmokie --models /downloads/ai-models-cache
RUN --mount=type=cache,id=rhythmokie-ai-models,target=/downloads/ai-models-cache \
    mkdir -p /opt/rhythmokie-assets/models \
    && cp -a /downloads/ai-models-cache/. /opt/rhythmokie-assets/models/

# Tool helper changes and failed tool downloads do not invalidate the model layer.
COPY .rom_docker/build_tools.py .rom_docker/artifacts.py .rom_docker/check_models.py \
    .rom_docker/prepare_uvr_assets.py .rom_docker/prepare_spleeter_assets.py \
    /opt/rhythmokie/.rom_docker/
RUN python /opt/rhythmokie/.rom_docker/build_tools.py \
    --output /opt/rhythmokie-assets/tools --tool appimagetool-x86_64.AppImage
RUN python /opt/rhythmokie/.rom_docker/build_tools.py \
    --output /opt/rhythmokie-assets/tools --tool runtime-x86_64
RUN python /opt/rhythmokie/.rom_docker/artifacts.py record \
    --source /opt/rhythmokie --image-assets /opt/rhythmokie-assets

ENV HF_HUB_OFFLINE=1 \
    PIP_CACHE_DIR=/downloads/pip \
    XDG_CACHE_HOME=/downloads/xdg \
    PYINSTALLER_CONFIG_DIR=/downloads/pyinstaller \
    PYTHONPATH=/workspace/src
RUN python /opt/rhythmokie/.rom_docker/check_models.py \
    --source /opt/rhythmokie --models /opt/rhythmokie-assets/models

WORKDIR /workspace
USER builder
CMD ["bash", "/workspace/.rom_docker/build_app.sh", "appimage"]
