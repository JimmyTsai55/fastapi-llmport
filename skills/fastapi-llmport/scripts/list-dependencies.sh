#!/bin/bash
# =============================================================================
# Dependency analysis script
#
# Analyzes the import dependencies between layers
#
# Usage:
#   ./skill/scripts/list-dependencies.sh
#   ./skill/scripts/list-dependencies.sh services    # Analyze only the services layer
# =============================================================================

set -e

PROJECT_ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
APP_DIR="$PROJECT_ROOT/app"

CYAN='\033[0;36m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

TARGET_LAYER="$1"

echo "=========================================="
echo "  Dependency analysis"
echo "=========================================="
echo ""

analyze_layer() {
    local layer=$1
    local layer_dir="$APP_DIR/$layer"

    if [ ! -d "$layer_dir" ]; then
        return
    fi

    echo -e "${CYAN}【$layer layer】${NC}"
    echo ""

    # Analyze import sources
    echo "  Dependent modules:"

    # Internal app dependencies
    grep -rh "^from app\." "$layer_dir" 2>/dev/null | \
        sed 's/from app\.\([^. ]*\).*/  - app.\1/' | \
        sort | uniq || true

    # External dependencies
    echo ""
    echo "  External packages:"
    grep -rh "^import \|^from " "$layer_dir" 2>/dev/null | \
        grep -v "^from app\." | \
        grep -v "^from \." | \
        grep -v "^import logging" | \
        grep -v "^import asyncio" | \
        grep -v "^import json" | \
        grep -v "^import re" | \
        grep -v "^from typing" | \
        grep -v "^from dataclasses" | \
        grep -v "^from enum" | \
        grep -v "^from pathlib" | \
        grep -v "^from collections" | \
        sed 's/from \([^. ]*\).*/  - \1/' | \
        sed 's/import \([^. ]*\).*/  - \1/' | \
        sort | uniq || echo "  (none)"

    echo ""
    echo "  ─────────────────────────────"
    echo ""
}

# Define the layer order (top to bottom)
LAYERS=("api" "use_cases" "services" "protocols" "adapters" "core" "schemas" "exceptions" "utils")

if [ -n "$TARGET_LAYER" ]; then
    analyze_layer "$TARGET_LAYER"
else
    for layer in "${LAYERS[@]}"; do
        analyze_layer "$layer"
    done
fi

# -----------------------------------------------------------------------------
# Dependency rule checks
# -----------------------------------------------------------------------------
echo "=========================================="
echo "  Dependency rules"
echo "=========================================="
echo ""
echo -e "${GREEN}Correct dependency direction:${NC}"
echo "  API → Use Case → Service → Protocol"
echo "  Adapter → Protocol"
echo "  Adapter → External SDK"
echo ""
echo -e "${YELLOW}Forbidden dependencies:${NC}"
echo "  Service → Adapter"
echo "  Service → External SDK"
echo "  Protocol → Any other layer"
echo ""
