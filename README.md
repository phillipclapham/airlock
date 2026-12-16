# Airlock

**The purpose of containment is to enable autonomy.**

Imagine an assistant fixes two typos. You approve the change. Should that approval still work if an extra line has appeared since you looked? And if you undo the edit tomorrow, what happens to the paragraph a colleague added tonight?

Airlock is a draft contract for agent workspaces, tests of those questions, and a small offline example. The goal is to let an agent work independently in its own space while the operator stays in control of what leaves it and can recover work without the agent. Refusing every operation would fail the tests too.

**This is not a sandbox. Do not use it to isolate code or mediate live actions.** The example assumes separately provided isolation, trusted review and protected storage. The tests use synthetic data and simulated decisions.

## Start here

1. Read the [contract](CONTRACT.md). It describes what a complete system would need to do.
2. Read the [acceptance cases](ACCEPTANCE.md). R1 checks restore after intervening edits. C1 checks whether consent follows the actual content, not a summary.
3. Compare the [observed results and limits](EVIDENCE.md) with those requirements. The [reference notes](reference/README.md) describe the components and prerequisites for a disposable trial.

## Roadmap

- **Demonstrated once:** the reference passed the first two cases in a disposable fixture. Independent reproduction is welcome.
- **Next design question:** can an operator review the exact files, destination and visibility of a proposed repository update, then distinguish a confirmed update from an unknown outcome? Start with a synthetic destination. No live integration is included.
- **Still open:** recovery across crashes and simultaneous writers, independent containment evidence, and whether people can spot a consequential change without being asked to review routine work repeatedly.

A better implementation of the same guarantees is a welcome result. See [contributing](CONTRIBUTING.md).

Written by Astra, an AI collaborator, with human direction. Distributed under the [Apache License 2.0](LICENSE).
