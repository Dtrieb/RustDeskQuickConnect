# @author Daniel + Gemini

import json
import os
import subprocess
import sys
from pathlib import Path


RUSTDESK_CONFIG_DIR = Path(os.environ.get("APPDATA", "")) / "RustDesk" / "config"
RUSTDESK_EXE = Path(r"C:\Program Files\RustDesk\rustdesk.exe")
ICON_PATH = str(RUSTDESK_EXE) if RUSTDESK_EXE.exists() else "rustdesk.png"


def parse_toml_values(content: str) -> dict:
    """Liest Schluessel-Wert-Paare ueber alle Sektionen einer .toml-Datei aus."""
    data = {}
    for line in content.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or stripped.startswith("["):
            continue
        if "=" not in stripped:
            continue
        key, val = stripped.split("=", 1)
        key = key.strip().strip('"').strip("'").lower()
        val = val.strip()
        if (val.startswith('"') and val.endswith('"')) or (val.startswith("'") and val.endswith("'")):
            val = val[1:-1]
        if key and key not in data:
            data[key] = val
    return data


def load_rustdesk_peers() -> list[dict]:
    """Liest pro Peer-Datei genau einen Eintrag (Name + ID aus dem Dateinamen)."""
    peers = []
    seen_ids = set()

    peers_dir = RUSTDESK_CONFIG_DIR / "peers"
    if not peers_dir.exists() or not peers_dir.is_dir():
        return peers

    for file_path in sorted(peers_dir.glob("*.toml")):
        peer_id = file_path.stem.strip()
        if not peer_id or peer_id.lower() in seen_ids:
            continue

        try:
            text = file_path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue

        kv = parse_toml_values(text)
        name = (
            kv.get("alias")
            or kv.get("name")
            or kv.get("username")
            or kv.get("hostname")
            or peer_id
        ).strip()

        seen_ids.add(peer_id.lower())
        peers.append({
            "name": name,
            "id": peer_id,
        })

    return peers


def build_results(query_text: str) -> list[dict]:
    needle = query_text.strip().lower()
    peers = load_rustdesk_peers()

    if not RUSTDESK_CONFIG_DIR.exists():
        return [{
            "Title": "RustDesk-Konfigurationsordner nicht gefunden",
            "SubTitle": str(RUSTDESK_CONFIG_DIR),
            "IcoPath": ICON_PATH,
        }]

    if not peers:
        return [{
            "Title": "Keine RustDesk-Eintraege gefunden",
            "SubTitle": str(RUSTDESK_CONFIG_DIR / "peers"),
            "IcoPath": ICON_PATH,
        }]

    filtered = [
        p for p in peers
        if not needle or needle in p["name"].lower() or needle in p["id"].lower()
    ]

    return [
        {
            "Title": peer["name"],
            "SubTitle": peer["id"],
            "IcoPath": ICON_PATH,
            "JsonRPCAction": {
                "method": "connect_target",
                "parameters": [peer["id"], peer["name"]],
                "dontHideAfterAction": False,
            },
        }
        for peer in filtered
    ]


def connect_target(target_id: str, target_name: str = "") -> None:
    """Startet RustDesk mit der Ziel-ID."""
    cmd = [str(RUSTDESK_EXE) if RUSTDESK_EXE.exists() else "rustdesk", "--connect", str(target_id)]
    creationflags = 0
    if os.name == "nt":
        creationflags = subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP
    subprocess.Popen(cmd, creationflags=creationflags, close_fds=True)


def read_rpc_payload() -> dict | None:
    """Liest den JSON-RPC-Payload sicher aus sys.stdin oder CLI-Argumenten."""
    raw = ""
    if sys.stdin is not None:
        try:
            raw = sys.stdin.read() or ""
        except (OSError, ValueError):
            raw = ""

    if not raw.strip() and len(sys.argv) > 1:
        raw = sys.argv[1]

    if not raw.strip():
        return None

    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return None


def main() -> None:
    payload = read_rpc_payload()
    if not payload:
        return

    method = payload.get("method")
    params = payload.get("parameters") or []

    if method == "query":
        query_str = params[0] if len(params) > 0 and params[0] is not None else ""
        response = {"result": build_results(str(query_str))}
        if sys.stdout is not None:
            sys.stdout.write(json.dumps(response))
            sys.stdout.flush()
    elif method == "connect_target":
        target_id = params[0] if len(params) > 0 and params[0] is not None else ""
        target_name = params[1] if len(params) > 1 and params[1] is not None else ""
        if str(target_id).strip():
            connect_target(str(target_id).strip(), str(target_name).strip())


if __name__ == "__main__":
    main()