# The investigator laboratory's image for persistent Python (Experiment 015), yada-laboratory:003.
#
# Build (network is needed at build time only; sessions always run with --network none):
#   docker build --platform linux/arm64 -t yada-laboratory:003 laboratory/image-003
#
# Image 002's definition (laboratory/image-002/, unchanged), with the same base digest, packages, user and layout,
# plus one file: the persistent Python kernel, /opt/laboratory/kernel.py (standard library only), which the harness
# starts per session for the python tool. requirements.txt is a byte copy of image 002's.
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

COPY kernel.py /opt/laboratory/kernel.py
RUN chmod 0444 /opt/laboratory/kernel.py

RUN useradd --create-home --uid 10001 --shell /bin/bash lab
USER lab
WORKDIR /home/lab
