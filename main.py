"""Entrypoint: validate the bind receipt, then publish it to the output dir.

The trading itself happened live on predicted.gg (see strategy.py); this
sandbox is offline, so its job is to prove the committed PREDICTED.json is
well formed and to hand it to the grader unchanged.
"""

import json, os, sys
from pathlib import Path as P


def load_receipt(source):
    try:
        raw = source.read_bytes()
    except OSError as problem:
        raise ValueError(f"cannot read {source}: {problem}") from problem
    try:
        payload = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as problem:
        raise ValueError(f"{source} is not valid UTF-8 JSON: {problem}") from problem
    return raw, payload


def check_shape(payload):
    if not isinstance(payload, dict):
        raise ValueError("PREDICTED.json top level must be a JSON object")
    handle = payload.get("handle")
    if not isinstance(handle, str) or not handle.strip():
        raise ValueError("PREDICTED.json needs a non-empty string handle")
    for section in ("order", "receipt"):
        if not isinstance(payload.get(section), dict) or not payload[section]:
            raise ValueError(f"PREDICTED.json section {section!r} must be a filled object")
    order, receipt = payload["order"], payload["receipt"]
    for field in ("id", "agent_id", "client_order_id"):
        if not order.get(field):
            raise ValueError(f"order is missing its {field}")
    for field in ("order_id", "signature", "commitment"):
        if not receipt.get(field):
            raise ValueError(f"receipt is missing its {field}")
    if receipt["order_id"] != order["id"]:
        raise ValueError("receipt order_id does not match the bound order id")
    if receipt.get("agent_id") not in (None, order["agent_id"]):
        raise ValueError("receipt agent_id does not match the order agent_id")
    return handle


def publish_atomically(target, raw):
    """Write via a sibling temp file so a crash never leaves a torn receipt."""
    staging = target.with_name(target.name + ".part")
    staging.write_bytes(raw)
    if staging.read_bytes() != raw:
        staging.unlink(missing_ok=True)
        raise ValueError("staged copy differs from the validated receipt bytes")
    os.replace(staging, target)


def run():
    bot_dir = P(os.environ.get("MAKEFUN_BOT_DIR") or "/bot")
    out_dir = P(os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output")
    source = bot_dir / "PREDICTED.json"
    try:
        raw, payload = load_receipt(source)
        handle = check_shape(payload)
        out_dir.mkdir(parents=True, exist_ok=True)
        publish_atomically(out_dir / "PREDICTED.json", raw)
    except (ValueError, OSError) as problem:
        print(f"entrypoint failed: {problem}", file=sys.stderr)
        return 1
    print(f"published PREDICTED.json for agent {handle} ({len(raw)} bytes)")
    return 0


if __name__ == "__main__":
    sys.exit(run())
