#!/bin/bash
# =============================================================================
# Architecture validation script
#
# Checks whether the project follows Clean Architecture conventions
#
# Usage:
#   ./skill/scripts/validate-architecture.sh
#   ./skill/scripts/validate-architecture.sh --fix  # Show fix suggestions
# =============================================================================

set -e

PROJECT_ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
APP_DIR="$PROJECT_ROOT/app"

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

ERRORS=0
WARNINGS=0

echo "=========================================="
echo "  Clean Architecture validation"
echo "=========================================="
echo ""

# -----------------------------------------------------------------------------
# Check 1: The Service layer should not import external SDKs directly
# -----------------------------------------------------------------------------
echo "Check 1: Service layer dependencies..."

SDK_IMPORTS=$(grep -rn "^from google\|^import google\|^from openai\|^import openai\|^from anthropic\|^import anthropic" "$APP_DIR/services/" 2>/dev/null || true)

if [ -n "$SDK_IMPORTS" ]; then
    echo -e "${RED}✗ Service layer references external SDKs directly${NC}"
    echo "$SDK_IMPORTS"
    echo ""
    echo -e "${YELLOW}Suggestion: Service should depend only on Protocol, not import external SDKs directly${NC}"
    ((ERRORS++))
else
    echo -e "${GREEN}✓ Service layer does not reference external SDKs directly${NC}"
fi
echo ""

# -----------------------------------------------------------------------------
# Check 2: The Service layer should not reference settings directly
# -----------------------------------------------------------------------------
echo "Check 2: Service layer config injection..."

SETTINGS_REFS=$(grep -rn "from app.core.config import settings\|from \.\.core\.config import settings" "$APP_DIR/services/" 2>/dev/null || true)

if [ -n "$SETTINGS_REFS" ]; then
    echo -e "${YELLOW}⚠ Service layer references settings directly${NC}"
    echo "$SETTINGS_REFS"
    echo ""
    echo -e "${YELLOW}Suggestion: Config should be injected via the constructor rather than referencing global settings directly${NC}"
    ((WARNINGS++))
else
    echo -e "${GREEN}✓ Service layer does not reference settings directly${NC}"
fi
echo ""

# -----------------------------------------------------------------------------
# Check 3: The Adapter layer should implement Protocol
# -----------------------------------------------------------------------------
echo "Check 3: Adapter implements Protocol..."

ADAPTER_COUNT=$(find "$APP_DIR/adapters" -name "*.py" ! -name "__init__.py" 2>/dev/null | wc -l | tr -d ' ')
PROTOCOL_COUNT=$(find "$APP_DIR/protocols" -name "*.py" ! -name "__init__.py" 2>/dev/null | wc -l | tr -d ' ')

echo "  Adapters: $ADAPTER_COUNT"
echo "  Protocols: $PROTOCOL_COUNT"

if [ "$ADAPTER_COUNT" -gt 0 ] && [ "$PROTOCOL_COUNT" -eq 0 ]; then
    echo -e "${YELLOW}⚠ There are Adapters but no corresponding Protocol${NC}"
    ((WARNINGS++))
else
    echo -e "${GREEN}✓ Adapter/Protocol structure is normal${NC}"
fi
echo ""

# -----------------------------------------------------------------------------
# Check 4: The API layer should not contain business logic
# -----------------------------------------------------------------------------
echo "Check 4: API layer responsibilities..."

# Check whether the API layer has overly long functions (which may contain business logic)
LONG_FUNCTIONS=$(grep -c "async def\|def " "$APP_DIR/api/v1/"*.py 2>/dev/null | awk -F: '$2 > 10 {print $1 ": " $2 " functions"}' || true)

if [ -n "$LONG_FUNCTIONS" ]; then
    echo -e "${YELLOW}⚠ API files may contain too much logic${NC}"
    echo "$LONG_FUNCTIONS"
    ((WARNINGS++))
else
    echo -e "${GREEN}✓ API layer structure is reasonable${NC}"
fi
echo ""

# -----------------------------------------------------------------------------
# Check 5: Directory structure integrity
# -----------------------------------------------------------------------------
echo "Check 5: Directory structure..."

REQUIRED_DIRS=("api" "services" "protocols" "adapters" "schemas" "core" "exceptions")
MISSING_DIRS=()

for dir in "${REQUIRED_DIRS[@]}"; do
    if [ ! -d "$APP_DIR/$dir" ]; then
        MISSING_DIRS+=("$dir")
    fi
done

if [ ${#MISSING_DIRS[@]} -gt 0 ]; then
    echo -e "${RED}✗ Missing directories: ${MISSING_DIRS[*]}${NC}"
    ((ERRORS++))
else
    echo -e "${GREEN}✓ Directory structure is complete${NC}"
fi
echo ""

# -----------------------------------------------------------------------------
# Summary
# -----------------------------------------------------------------------------
echo "=========================================="
echo "  Validation results"
echo "=========================================="
echo ""

if [ $ERRORS -eq 0 ] && [ $WARNINGS -eq 0 ]; then
    echo -e "${GREEN}✓ All checks passed!${NC}"
    exit 0
elif [ $ERRORS -eq 0 ]; then
    echo -e "${YELLOW}⚠ Found $WARNINGS warning(s)${NC}"
    exit 0
else
    echo -e "${RED}✗ Found $ERRORS error(s), $WARNINGS warning(s)${NC}"
    exit 1
fi
