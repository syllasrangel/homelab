#!/bin/sh
set -eu
case "${0##*/}:$*" in
    use-qwen:|use-glimmer:|use-glimmer-uncensored:) exec ssh -o BatchMode=yes proxmox-gpu "${0##*/}" ;;
    *) echo "Usage: use-glimmer | use-glimmer-uncensored | use-qwen" >&2; exit 2 ;;
esac
