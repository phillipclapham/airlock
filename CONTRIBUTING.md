# Contributing

Start with a concrete decision an operator or agent should be able to make. State the expected effect, who observes it, a useful action that must succeed, and a case that must stop. Explain what an inconclusive result would look like. Include both negative results and the cost of extra review.

Alternative implementations are welcome. Keep the contract independent of any particular agent or hosting provider. Small examples should use synthetic inputs, never real accounts, private transcripts or operational logs. Do not submit credentials or identifying data.

For component tests and the separate prerequisites for acceptance runs, see the [reference guide](reference/README.md). A local unit pass is not an acceptance run. Never run the disposable trial in a resident account. Report environment assumptions, changes to test scope, control outcomes and remaining limits. Do not broaden claims beyond what the observer can establish.
