# Signal Notary — a Walrus learning project

A tiny CLI that commits a trading signal to Walrus, reads it back, and proves
(by hand) that it is tamper-evident and timestamped on Sui. This is a miniature
of a "verifiable signal marketplace": the part that makes a track record
impossible to fake.

You write the logic yourself — the file `notary.py` is stubbed with TODOs and
self-check `assert`s. Fill them in one milestone at a time.

Reference while you build: the official examples at
`MystenLabs/walrus/docs/examples/python` — especially `hello_walrus_jsonapi.py`
(store + read + verify the Sui object) and `utils.py` (`num_to_blob_id`).

---

## M0 — Setup & smoke test

Follow the Walrus getting-started guide (Testnet, CLI path):

```sh
# install tooling
curl -sSfL https://raw.githubusercontent.com/Mystenlabs/suiup/main/install.sh | sh
suiup install sui
suiup install walrus

# walrus client config (Testnet + Mainnet contexts)
curl --create-dirs https://docs.wal.app/setup/client_config.yaml \
  -o ~/.config/walrus/client_config.yaml

# sui client -> choose Testnet, fullnode https://fullnode.testnet.sui.io:443, ed25519
sui client

# fund: get SUI from https://faucet.sui.io/ (select Testnet), then:
walrus get-wal --context testnet
sui client balance          # confirm you have SUI + WAL
walrus info                 # should show "Epoch duration: 1day" on Testnet
```

Smoke test: run the official `hello_walrus_jsonapi.py` unchanged. If it prints
"Blob ID matches certificate!", your whole stack works. Only then start M1.

Set your paths at the top of `notary.py` (PATH_TO_WALRUS, PATH_TO_WALRUS_CONFIG).

## M1 — Commit a signal
Store `signals/sample_signal.json` for a couple of epochs. Capture the Blob ID
and the Sui object ID. Learn: blobs, `--epochs` (lifetime), content-addressing.

## M2 — The tamper experiment (the "aha")
Read the blob back; confirm bytes are identical. Then change ONE character of the
signal, store again, and watch the Blob ID change. That is tamper-evidence with
your own eyes — same content always yields the same Blob ID; any edit yields a
new one.

## M3 — Verify the on-chain certificate
Query the Sui object (`sui_getObject`). Confirm `num_to_blob_id(object.blob_id)`
equals your Blob ID, and read `previousTransaction` — proof of WHEN it was
committed. Learn: Sui binding, point of availability, storage epochs.

## M4 — Commit-reveal (stretch)
Store `SHA-256(signal)` publicly first (the commitment). Keep the signal secret.
Later, store the full signal and verify its hash matches the earlier commitment.
This is how a marketplace proves "I committed to this trade before it happened"
without leaking it to non-subscribers. Production upgrade path: replace the bare
hash with Seal (`@mysten/seal`) for threshold encryption + on-chain access
control.

## M5 — A standalone verifier (stretch)
Given only a Blob ID, fetch it, recompute, and confirm it's still available and
certified on Sui. This is the seed of your "verification score" service.
