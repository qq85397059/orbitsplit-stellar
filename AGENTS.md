# AGENTS.md

OrbitSplit: atomic split payments on Stellar testnet.

## Run

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python demo.py --total 12.5        # full testnet demo + verify
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python -m orbitsplit verify 52974897d06c1815a66578f6c7109e37daf4126efcb974e198c0037d49b63264
```

No env vars or secrets needed. Demo keys are ephemeral, in-memory only.
Never commit keys, `.env`, or `.venv/`.
