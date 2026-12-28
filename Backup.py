import os
import json
import requests
from datetime import datetime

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
os.makedirs(backup_dir, exist_ok=True)
timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M")

# Note: NX-OS RESTCONF uses dot notation (yang.data+json)
headers = {
    "Accept": "application/yang.data+json",
    "Content-Type": "application/yang.data+json",
}

for dev in devices:
    url = f"https://{dev['ip']}/restconf/data/Cisco-NX-OS-device:System?content=config"
    print(f"Fetching NX-OS RESTCONF config from {dev['name']} ({dev['ip']})...")

    try:
        response = requests.get(
            url,
            auth=(USERNAME, PASSWORD),
            headers=headers,
            verify=False,
            timeout=15,
        )
        response.raise_for_status()

        filename = f"{dev['name']}_{dev['ip']}_{timestamp}.json"
        filepath = os.path.join(backup_dir, filename)

        with open(filepath, "w") as f:
            json.dump(response.json(), f, indent=2)

        print(f"  [OK] Saved -> {filepath}")

    except Exception as e:
        print(f"  [FAILED] {dev['name']} ({dev['ip']}): {e}")
