import os
import glob
import json
import requests

# Suppress self-signed SSL certificate warnings
requests.packages.urllib3.disable_warnings()

# Load device inventory from devices.json
inventory_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "devices.json")
with open(inventory_path, "r") as f:
    devices = json.load(f)

USERNAME = os.environ.get("NXOS_USER")
PASSWORD = os.environ.get("NXOS_PASS")

if not USERNAME or not PASSWORD:
    raise ValueError("Missing NXOS_USER or NXOS_PASS environment variables.")

backup_dir = os.path.expanduser("~/DevNetBackups/backups")

restconf_headers = {
    "Accept": "application/yang.data+json",
    "Content-Type": "application/yang.data+json",
}

PRIORITY_ORDER = [
    "fm-items",
    "inst-items",
    "bd-items",
    "intf-items",
    "ipv4-items",
    "ipv6-items",
    "bgp-items",
    "ospf-items",
    "evpn-items",
]

for dev in devices:
    pattern = os.path.join(backup_dir, f"{dev['name']}_{dev['ip']}_*.json")
    matching_files = sorted(glob.glob(pattern))

    if not matching_files:
        print(f"[SKIPPED] No backup file found for {dev['name']} ({dev['ip']})")
        continue

    latest_backup = matching_files[-1]
    print(f"Restoring {dev['name']} ({dev['ip']}) from {os.path.basename(latest_backup)}...")

    try:
        with open(latest_backup, "r") as f:
            full_backup = json.load(f)

        system_data = full_backup.get("System") or full_backup.get("Cisco-NX-OS-device:System") or {}

        if not system_data:
            print(f"  [ERROR] Could not find System container in {latest_backup}")
            continue

        ordered_keys = [k for k in PRIORITY_ORDER if k in system_data] + [
            k for k in system_data.keys() if k not in PRIORITY_ORDER
        ]

        for child_key in ordered_keys:
            child_value = system_data[child_key]
            if not isinstance(child_value, dict) or not child_value:
                continue

            child_url = f"https://{dev['ip']}/restconf/data/Cisco-NX-OS-device:System/{child_key}"

            res = requests.patch(
                child_url,
                auth=(USERNAME, PASSWORD),
                headers=restconf_headers,
                json=child_value,
                verify=False,
                timeout=30,
            )

            if res.ok:
                print(f"  [OK] {child_key}")
            elif child_key in PRIORITY_ORDER:
                print(f"  [WARN] {child_key} ({res.status_code}): {res.text.strip()}")

        print(f"  [DONE] Finished restoring {dev['name']} ({dev['ip']})")

    except Exception as e:
        print(f"  [FAILED] {dev['name']} ({dev['ip']}): {e}")
