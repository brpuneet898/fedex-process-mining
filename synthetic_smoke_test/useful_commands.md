# Month-1 verification commands (synthetic only)

Run from the **repository root**, using Python 3.13.7 (exact patch version). See [`verification/README.md`](../verification/README.md) for the three-commit workflow and exact commands.

```powershell
py -3.13 --version
py -3.13 verification/verify_month1.py
```

The source patch must already be committed and the checkout clean. The runner creates a new isolated virtual environment and executes the full test suite and two smoke runs. Never pass real data. Do not cite old results as the corrected evidence.
