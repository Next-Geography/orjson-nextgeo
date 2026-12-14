# Builds the orjson-nextgeo CPython 3.8 wheel for Linux x86_64 (manylinux2014,
# glibc 2.17 or later, e.g. Debian 12). From the repository root:
#
#   docker build -f nextgeo/wheel.Dockerfile --output type=local,dest=dist .
#
# Rust 1.90 is the toolchain LAPGIS's image uses for its other Rust stages.
# /opt/py38/bin comes first on PATH because build.rs falls back to `python`
# when PYO3_PYTHON is not set (the image's own `python` is 2.7).
FROM ghcr.io/astral-sh/uv:0.13.15@sha256:9e1afff0fa28872489c48436636abdb8b81f1a7cb4ad2052e73cb28b834f0027 AS uv
FROM rust:1.90-slim-bookworm@sha256:64232e656c058f4468e8d024e990acff04f0fd5a5c0a88a574dc37773d7325c9 AS rust

FROM quay.io/pypa/manylinux2014_x86_64@sha256:87d00d62fe5a878c2ac82a1b6dd025b930ff665db6204298eff11f5d13cd0c35 AS build
COPY --from=uv /uv /usr/local/bin/uv
COPY --from=rust /usr/local/rustup /usr/local/rustup
COPY --from=rust /usr/local/cargo /usr/local/cargo
ENV RUSTUP_HOME=/usr/local/rustup CARGO_HOME=/usr/local/cargo \
    UV_PYTHON_INSTALL_DIR=/opt/uv-python UV_NO_CACHE=1 \
    PATH=/opt/py38/bin:/usr/local/cargo/bin:$PATH
RUN uv python install 3.8.20 \
 && uv venv --python 3.8.20 /opt/py38 \
 && uv venv --python 3.8.20 /opt/maturin \
 && uv pip install --python /opt/maturin 'maturin==1.9.6'
COPY . /src
WORKDIR /src
RUN /opt/maturin/bin/maturin build --release --locked --strip \
      --compatibility manylinux2014 --interpreter /opt/py38/bin/python --out /wheels \
 && ls -l /wheels

FROM scratch
COPY --from=build /wheels/ /
