# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""vibey holds one JSON-RPC peer: it lives in `vibey.jsonrpc.runners` and nowhere else.

The MCP server, the ACP agent and the local runner's MCP client speak through one codec, one
error vocabulary and one peer (SP-LOOPS Phase 5 R1). A second copy anywhere else under `src/vibey` would be
two implementations of one wire format drifting apart, so this fails the moment one returns.
Module-level test functions rather than a class with an interface beside it (ADR-0016).
"""

import importlib
import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
VIBEY = REPO / "src" / "vibey"
PEER_CLASSES = re.compile(r"^class (JsonRpcPeer|JsonRpcCodec|RpcError)\b", re.MULTILINE)


def test_vibey_holds_no_second_jsonrpc_peer() -> None:
    assert not (VIBEY / "infrastructure" / "jsonrpc").exists(), (
        "src/vibey/infrastructure/jsonrpc is back; the peer lives in vibey.jsonrpc.runners"
    )
    home = VIBEY / "jsonrpc" / "runners"
    defining = sorted(
        str(path.relative_to(REPO))
        for path in VIBEY.rglob("*.py")
        if PEER_CLASSES.search(path.read_text(encoding="utf-8")) and home not in path.parents
    )
    assert defining == [], f"src/vibey defines a second JSON-RPC peer: {defining}"
    held = {
        path.name
        for path in home.rglob("*.py")
        if PEER_CLASSES.search(path.read_text(encoding="utf-8"))
    }
    assert held == {"json_rpc_codec.py", "rpc_error.py", "json_rpc_peer.py"}
    peer = importlib.import_module("vibey.jsonrpc.runners.services.json_rpc_peer")
    assert peer.JsonRpcPeer.__name__ == "JsonRpcPeer"
