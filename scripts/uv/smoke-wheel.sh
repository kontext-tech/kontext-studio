#!/usr/bin/env bash
# Install the freshly built unified wheel and smoke-test its CLI entry points.
set -euo pipefail

WHEEL=$(ls dist/python/kontext_studio-*.whl | head -n1)
uv tool install --force "$WHEEL"
kontext --help
kontext serve --help
