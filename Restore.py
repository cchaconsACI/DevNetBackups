import os
import glob
import json
import requests

# Suppress self-signed SSL certificate warnings
requests.packages.urllib3.disable_warnings()

devices = [
    {"name": "site1-spine1", "ip": "10.10.20.171"},
    {"name": "site1-spine2", "ip": "10.10.20.172"},
    {"name": "backbone", "ip": "10.10.20.177"},
    {"name": "site2-spine1", "ip": "10.10.20.178"},
]

USERNAME = "admin"
PASSWORD = "C1sco12345"

backup_dir = os.path.expanduser("~/DevNetBackups/backups")

restconf_headers = {
    "Accept": "application/yang.data+json",
    "Content-Type": "application/yang.data+json",
}

nxapi_headers = {
    "Content-Type": "application/json",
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
    nxapi_url = f"https://{dev['ip']}/ins"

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

            # Send child_value directly without wrapping it in {child_key: ...}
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

        # Save running-config to startup-config using NX-API CLI
        save_payload = {
            "ins_api": {
                "version": "1.0",
                "type": "cli_conf",
                "chunk": "0",
                "sid": "1",
                "input": "copy running-config startup-config",
                "output_format": "json",
            }
        }

        save_response = requests.post(
            nxapi_url,
            auth=(USERNAME, PASSWORD),
            headers=nxapi_headers,
            json=save_payload,
            verify=False,
            timeout=30,
        )
        save_response.raise_for_status()

        save_result = save_response.json()
        cli_code = save_result["ins_api"]["outputs"]["output"]["code"]
        if str(cli_code) == "200":
            print("  [OK] Saved running-config to startup-config")
        else:
            msg = save_result["ins_api"]["outputs"]["output"].get("msg", "Unknown error")
            print(f"  [WARNING] Save failed: {msg}")

    except Exception as e:
        print(f"  [FAILED] {dev['name']} ({dev['ip']}): {e}")
