# The investigator laboratory's enriched image (Experiment 012), yada-laboratory:002.
#
# Build (network is needed at build time only; sessions always run with --network none):
#   docker build --platform linux/arm64 -t yada-laboratory:002 laboratory/image-002
#
# The same base image (by digest), user and layout as yada-laboratory:001 (laboratory/image/, unchanged), plus:
# - document and analysis libraries for Python, pinned and hash-checked (requirements.txt);
# - shell utilities: unzip, ripgrep, jq, and strings (from binutils), pinned to Debian bookworm versions.
# Nothing is installed at run time. Debian dependencies of the pinned packages follow the bookworm archive; the exact
# installed set is recorded in the image manifest (eval/experiments/laboratory/exp-012/image-manifest.json).
FROM python:3.12-slim-bookworm@sha256:632b142d1919e68b62ff253ce73cec78dc0ea7ae7809f096f50e36311ac3d0b2

RUN apt-get update \
    && apt-get install --yes --no-install-recommends \
        file=1:5.44-3 \
        unzip=6.0-28+deb12u1 \
        ripgrep=13.0.0-4+b2 \
        jq=1.6-2.1+deb12u3 \
        binutils=2.40-2 \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir --no-compile --require-hashes --no-deps -r /tmp/requirements.txt \
    && pip check \
    && rm /tmp/requirements.txt

RUN useradd --create-home --uid 10001 --shell /bin/bash lab
USER lab
WORKDIR /home/lab
