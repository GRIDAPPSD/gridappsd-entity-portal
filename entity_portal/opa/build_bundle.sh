#!/bin/bash
# Build OPA policy bundle from .rego files and data.
# The bundle is served by nginx and auto-polled by OPA.
set -e

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"

cd "$SCRIPT_DIR"

echo "Building OPA bundle..."
opa build \
    --bundle policies/ \
    --bundle data/ \
    -o bundles/bundle.tar.gz

echo "Bundle built at: $SCRIPT_DIR/bundles/bundle.tar.gz"
