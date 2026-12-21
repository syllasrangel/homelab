#!/usr/bin/env python3
"""Publish the normal VRAM reservation before media can borrow from Strata."""

import json
import os
import sys
import time
import urllib.request

endpoint, reserve = sys.argv[1:]
reserve = int(reserve)
request = urllib.request.Request(
    endpoint.rstrip("/") + "/vram",
    data=json.dumps({"reserve_mib": reserve}).encode(),
    headers={
        "Authorization": "Bearer " + os.environ["STRATA_API_KEY"],
        "Content-Type": "application/json",
    },
)
for attempt in range(5):
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            state = json.load(response)
        if state.get("status") != "ok" or state.get("reserve_mib") != reserve:
            raise RuntimeError(f"Strata did not activate its {reserve} MiB VRAM reserve")
        print(f"Strata VRAM reserve {reserve} MiB, {state['expert_slots']} expert slots")
        break
    except (OSError, ValueError, RuntimeError, KeyError) as error:
        if attempt == 4:
            raise SystemExit(f"Could not initialize Strata VRAM: {error}") from None
        time.sleep(2)
