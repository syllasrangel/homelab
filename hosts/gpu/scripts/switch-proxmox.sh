#!/bin/bash
set -euo pipefail
case "${0##*/}:$*" in
    use-glimmer:) model=glimmer ;;
    use-glimmer-uncensored:) model=glimmer-uncensored ;;
    use-qwen:) model=qwen ;;
    *) echo "Usage: use-glimmer | use-glimmer-uncensored | use-qwen" >&2; exit 2 ;;
esac
exec 9>/run/lock/modelo-gpu.lock
flock -n 9 || { echo "Outra troca está em andamento." >&2; exit 1; }
pct exec 221 -- /opt/strata-glimmer/switch.py "$model"
