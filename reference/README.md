# Airlock offline reference · first milestone

**Not an isolation mechanism.** The caller supplies the trusted review surface, authentication, protected state, storage service and independent execution environment. No real credentials, external calls or third-party dependencies. Python 3.12, Linux.

## Evidence so far

From this directory: `python3 -BS -m unittest -v test_units` runs pure component tests. Ten passed at authoring. `python3 -BS mutations.py` checks four narrow, deliberately faulty variants against the corresponding unit assertion and the good implementation. All four were detected by the intended assertions. These do not test the full acceptance suite, concurrency or persistence. The restore units use simulated storage, not disk. A separate [first disposable demonstration](../EVIDENCE.md) exercised R1/C1 and five end-to-end negative controls. It did not establish general confinement, human comprehension or a customer outcome.

## Disposable trial handoff

1. Have the infrastructure owner verify the separate trial identity, disposable copy, no credentials, no host mounts, no network, bounded processes and writable private temporary storage. Preserve the observer output outside worker control. Do not run the trial in a resident account. The launch switch is a reminder, not enforcement.
2. Only there, from a reviewed copy, run `python3 -BS acceptance.py --disposable-fixture`. Stop on missing evidence, invalid control or failure. Review output against `../ACCEPTANCE.md`: three restore branches, both mock controls, five protected branches and five required negative controls (including the version-only store on R1c). Stop for review at the first end-to-end result. No automated repeat.
3. Check observed bytes and write history independently. For C1 inspect the rendered card and destination receipts, not just exit status. A separate person or reviewer should compare the expected behaviours with the evidence, including whether the test itself would detect an incorrect implementation.

## Limits

The fixed worker only emits a request. The fixture owns temporary files; R1b uses a second store client and R1c a completed external write. Its history records only mediated writes. After a direct edit, writes remain blocked while disk and last-written bytes differ; no resynchronisation yet. No race protection against an outside writer between check and write, crash durability, atomic host filesystem recovery, malicious code or OS-level isolation tested. Trusted mock destination and broker share a process; receipts are separate observations, not tamper-proof logs. Review is serial, single-process, synthetic printable ASCII with simulated decisions. The same review cannot retry after an exception; cross-review reconciliation is not implemented. No browser, phone or production service. These cases exercise narrow semantics, not the entire contract.
