# First offline demonstration · 2026-12-14

One disposable Linux trial of the Python reference. An operator-side runner used a separate trial identity and synthetic data; the project reviewed its reported output. The tested scripts are in public commit `68092664` (local equivalent `66ce317`), not the later revisions of the evidence recorder and controls. This is a summary, not an independently reproducible record of the host configuration. No independent replication yet.

| Observation | Result | Limit |
|---|---|---|
| R1 recovery | 3/3: restored an uncontested edit and preserved both completed intervening edits | The direct edit changed bytes; no simultaneous write or crash test |
| C1 review | 6/6: one paired direct control and five protected cases | Simulated reviewer and local mock; no human comprehension or real delivery test |
| Negative controls | 5/5 deliberately faulty variants detected by their expected checks | Only those specific failures; not comprehensive coverage |

## What changed after review

A version counter alone did not account for an editor that wrote directly to disk. The reference now compares current bytes with its last mediated write, and R1c checks whether the test catches a deliberately version-only store. A mismatch blocks writes; the reference has no resynchronisation procedure. Matching bytes cannot prove that no intervening change occurred.

An initial trial environment setup was refused before the demonstration. That attempt supplied no passing evidence. The subsequent runner checks do not establish general confinement. The worker in R1 is fixed, the fixture records mediated writes, and the C1 broker and destination run in the same process. These observations do not establish independent, durable audit storage.

See [exact expectations](ACCEPTANCE.md) and [fixture limitations](reference/README.md). A result here is not a pass for the entire contract.
