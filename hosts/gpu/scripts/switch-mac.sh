#!/bin/sh
set -eu
case "${0##*/}:$*" in
    usar-qwen:|usar-glimmer:) exec ssh -o BatchMode=yes proxmox-gpu "${0##*/}" ;;
    *) echo "Use usar-glimmer ou usar-qwen." >&2; exit 2 ;;
esac
