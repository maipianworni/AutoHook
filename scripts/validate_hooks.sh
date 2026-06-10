#!/bin/bash
# Validate generated hook scripts for syntax and basic correctness

set -euo pipefail

SCRIPTS_DIR="${1:-.}"

echo "Validating hook scripts in $SCRIPTS_DIR..."

# Check if shellcheck is available
if command -v shellcheck &> /dev/null; then
    echo "Using shellcheck for validation..."
    find "$SCRIPTS_DIR" -name "*.sh" -exec shellcheck {} \;
else
    echo "shellcheck not found, using basic bash syntax check..."
    for script in "$SCRIPTS_DIR"/*.sh; do
        if [[ -f "$script" ]]; then
            echo "Checking $script..."
            bash -n "$script"
        fi
    done
fi

echo "Validation complete!"
