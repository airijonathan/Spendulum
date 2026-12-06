"""Save and load the workspace + transactions as a single JSON file.

Used for the "Download backup" / "Restore" buttons, and for autosaving to
user_data/workspace.json when you run Spendulum on your own computer.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from urllib.parse import urlparse

import pandas as pd

from .parsing import STANDARD_COLUMNS, empty_transactions
from .workspace import upgrade

PROJECT_ROOT = Path(__file__).resolve().parents[1]
LOCAL_SAVE_PATH = PROJECT_ROOT / "user_data" / "workspace.json"

# Addresses that mean "the browser is on the same computer as the app"
LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}


def choose_mode(browser_url: str | None, env_value: str | None = None) -> str:
    """Decide whether this visitor's data may be saved to a file.

    'local' - the browser is on the same computer as the app (you, running it
              yourself). Data is autosaved to user_data/workspace.json.
    'demo'  - anyone else, e.g. a visitor to the public deployment. Nothing is
              written to disk: data lives only in their browser session.

    Safe by default: anything we can't positively identify as local is 'demo'.
    SPENDULUM_MODE=demo can force demo mode, but there is deliberately no way
    to force saving on, so a deployment can't be misconfigured into mixing
    visitors' bank data in one shared file.
    """
    if (env_value or "").strip().lower() == "demo":
        return "demo"
    try:
        host = urlparse(browser_url or "").hostname or ""
    except ValueError:
        host = ""
    return "local" if host in LOCAL_HOSTS else "demo"


def dumps(ws: dict, transactions: pd.DataFrame) -> bytes:
    records = []
    if len(transactions):
        t = transactions[STANDARD_COLUMNS].copy()
        t["date"] = t["date"].dt.strftime("%Y-%m-%d")
        records = t.to_dict(orient="records")
    payload = {"app": "spendulum", **ws, "transactions": records}
    return json.dumps(payload, indent=2, ensure_ascii=False).encode("utf-8")


def loads(data: bytes) -> tuple[dict, pd.DataFrame]:
    """Parse a backup file. Raises ValueError if it isn't a Spendulum backup."""
    try:
        payload = json.loads(data.decode("utf-8-sig"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError("This file isn't valid JSON.") from exc
    if not isinstance(payload, dict) or payload.get("app") != "spendulum":
        raise ValueError("This doesn't look like a Spendulum backup file.")

    records = payload.pop("transactions", []) or []
    payload.pop("app", None)
    ws = upgrade(payload)

    if records:
        txns = pd.DataFrame(records)
        missing = set(STANDARD_COLUMNS) - set(txns.columns)
        if missing:
            raise ValueError(f"Backup is missing transaction fields: {', '.join(sorted(missing))}")
        txns = txns[STANDARD_COLUMNS].copy()
        txns["date"] = pd.to_datetime(txns["date"], format="%Y-%m-%d")
        txns["amount"] = txns["amount"].astype(float)
        txns["source_file"] = txns["source_file"].fillna("")
    else:
        txns = empty_transactions()
    return ws, txns


def save_to_disk(ws: dict, transactions: pd.DataFrame, path: Path | None = None) -> None:
    """Write atomically: to a temp file first, then swap it in."""
    path = path or LOCAL_SAVE_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_bytes(dumps(ws, transactions))
    os.replace(tmp, path)


def load_from_disk(path: Path | None = None) -> tuple[dict, pd.DataFrame] | None:
    path = path or LOCAL_SAVE_PATH
    if not path.exists():
        return None
    return loads(path.read_bytes())
