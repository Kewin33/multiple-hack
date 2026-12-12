# Workflow Copilot guest image: the pinned Cua Linux desktop plus a native text editor (AC-09).
# Build: docker build -t workflow-copilot-guest:1 docker/
# Use:   COPILOT_IMAGE=workflow-copilot-guest:1 uv run python -m copilot
FROM ghcr.io/trycua/linux@sha256:a54f40c5d5153d7d93b401081282d0aadc143bfb4352ea4efe65a3b135a0ae01
USER root
RUN apt-get update \
 && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends mousepad \
 && rm -rf /var/lib/apt/lists/*
