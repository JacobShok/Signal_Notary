# Signal Notary — fill in the TODOs one milestone at a time.
# The boilerplate (talking to the walrus CLI, converting blob IDs) is done for
# you. The Walrus *concepts* are left as TODOs — that's the part to learn.

import base64
import hashlib
import json
import os
import subprocess
import sys
import tempfile

import requests  # pip install requests

# ---- M0: set these to match your machine -----------------------------------
PATH_TO_WALRUS = "walrus"  # or absolute path to the walrus binary
PATH_TO_WALRUS_CONFIG = "/Users/jacobs/.config/walrus/client_config.yaml"
FULL_NODE_URL = "https://fullnode.testnet.sui.io:443"


# ---- Boilerplate you can just use ------------------------------------------
def run_walrus_json(command: dict) -> dict | list:
    """Send one JSON command to `walrus json` and return the parsed reply.
    Mirrors the official hello_walrus_jsonapi.py example."""
    payload = json.dumps({"config": PATH_TO_WALRUS_CONFIG, "command": command})
    result = subprocess.run(
        [PATH_TO_WALRUS, "json"],
        text=True, capture_output=True, input=payload,
    )
    if result.returncode != 0:
        raise RuntimeError(f"walrus error:\n{result.stderr}")
    return json.loads(result.stdout.strip())


def num_to_blob_id(blob_id_num: int) -> str:
    """Convert the on-chain numeric (u256) blob id to the base64 Blob ID.
    Copied from the official utils.py."""
    b = []
    for _ in range(32):
        b.append(blob_id_num & 0xFF)
        blob_id_num >>= 8
    assert blob_id_num == 0
    return base64.urlsafe_b64encode(bytes(b)).decode("ascii").strip("=")


# ---- M1: commit a signal ----------------------------------------------------
def store_signal(path: str, epochs: int = 2) -> tuple[str, str | None]:
    """Store the file at `path` on Walrus. Return (blob_id, sui_object_id)."""
    result = run_walrus_json({"store": {"files": [path], "epochs": epochs}})
    item = result[0]["blobStoreResult"]
    
    if "newlyCreated" in item:
        obj = item["newlyCreated"]["blobObject"]
        blob_id = obj["blobId"]
        sui_object_id = obj["id"]
        return (blob_id, sui_object_id)
    elif "alreadyCertified" in item:
        blob_id = item["alreadyCertified"]["blobId"]
        return (blob_id, None)
    else:
        raise ValueError(f"Unexpected store result: {item}")


# ---- M2: read back + tamper experiment -------------------------------------
def read_blob(blob_id: str) -> bytes:
    """Read a blob's raw bytes back from Walrus.

    Note: the docs' json example decodes reply["blob"] (base64 bytes). On THIS
    machine's walrus (v1.50.0) a json read returned only {"blobId": ...} with no
    "blob" field (verified empirically), so reply["blob"] raised KeyError. The
    direct `walrus read <id> --out <file>` subcommand is documented + worked here,
    so we use it as a version-robust wrapper.
    """

    with tempfile.NamedTemporaryFile(delete=False) as tmp:
        out_path = tmp.name
    try:
        result = subprocess.run(
            [PATH_TO_WALRUS, "read", blob_id,
             "--config", PATH_TO_WALRUS_CONFIG, "--out", out_path],
            text=True, capture_output=True,
        )
        if result.returncode != 0:
            raise RuntimeError(f"walrus read error:\n{result.stderr}")
        with open(out_path, "rb") as f:
            return f.read()
    finally:
        os.unlink(out_path)


def tamper_experiment():
    """Prove tamper-evidence by hand."""
    # --- A: store the original, prove the round-trip (bytes out == bytes in) ---
    blob_id_a, _ = store_signal("sample_signal.json")
    with open("sample_signal.json", "rb") as f:
        original_bytes = f.read()
    assert read_blob(blob_id_a) == original_bytes, "round-trip mismatch for original"
    print("blob_id_a (original): ", blob_id_a)

    # --- B: tamper ONE field in a COPY (never touch the source file) ---
    tampered_bytes = original_bytes.replace(b"long", b"short")
    with open("tampered_signal.json", "wb") as f:
        f.write(tampered_bytes)
    blob_id_b, _ = store_signal("tampered_signal.json")
    assert read_blob(blob_id_b) == tampered_bytes, "round-trip mismatch for tampered"
    print("blob_id_b (tampered): ", blob_id_b)

    # --- C: the punchline — near-identical content, completely different ids ---
    assert blob_id_a != blob_id_b, "blob ids matched?! content-addressing broken"
    print("DIFFERENT blob ids -> content-addressing = tamper-evidence")


# ---- M3: verify the on-chain certificate -----------------------------------
def verify_on_chain(blob_id: str, sui_object_id: str):
    #Confirm Sui's record of this blob matches, and show its timestamp.

    PAYLOAD = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "sui_getObject",
        "params": [sui_object_id, {"showContent": True, "showPreviousTransaction": True}],
    }
    response = requests.post(FULL_NODE_URL, json=PAYLOAD)

    onchain_blob_id = num_to_blob_id(int(response.json()["result"]["data"]["content"]["fields"]["blob_id"]))

    assert blob_id == onchain_blob_id

    prev_txn = response.json()["result"]["data"]["previousTransaction"]
    print(prev_txn)

# ---- M4: commit-reveal (stretch) -------------------------------------------
def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def commit_reveal_demo():

    with open("new_signal.json", "rb") as f:
        signal_bytes = f.read()
    
    commitment = sha256_hex(signal_bytes)

    with open("newfile.txt", "w") as f:
        f.write(commitment)

    store_signal("newfile.txt")
    
    """store actual signal as blob now"""

    reply_2 = store_signal("new_signal.json")

    var = read_blob(reply_2[0])

    verify_hash = sha256_hex(var)

    assert commitment == verify_hash, "error bud"


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "help"
    if cmd == "store":
        print(store_signal("sample_signal.json"))
    elif cmd == "tamper":
        tamper_experiment()
    elif cmd == "commit-reveal":
        commit_reveal_demo()
        print("it worked yay")
    else:
        print("usage: python notary.py [store|tamper|commit-reveal]")
