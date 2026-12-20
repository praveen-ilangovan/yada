# The laboratory's container image, Experiment 001 (container lifecycle only).
#
#   docker build --platform linux/arm64 -t yada-laboratory:001 laboratory/image
#
# The base already provides Bash 5.2, Python 3.12, GNU coreutils and findutils (checked 2026-12-20). Only `file` is
# missing from it, so `file` is the only addition.
FROM python:3.12-slim-bookworm@sha256:632b142d1919e68b62ff253ce73cec78dc0ea7ae7809f096f50e36311ac3d0b2

RUN apt-get update \
    && apt-get install --yes --no-install-recommends file \
    && rm -rf /var/lib/apt/lists/*

RUN useradd --create-home --uid 10001 --shell /bin/bash lab
USER lab
WORKDIR /home/lab
