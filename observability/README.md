# Transfer Observability Framework (draft 0.1)

A vendor neutral observability framework for scheduled file exchange between
organizations, built on Expected Transfer Manifests. Read [FRAMEWORK.md](FRAMEWORK.md).

| File | What it is |
|---|---|
| [FRAMEWORK.md](FRAMEWORK.md) | Principles, stage model, attributes, signals, SLIs, requirements, maturity levels |
| [stage-event.schema.json](stage-event.schema.json) | JSON Schema for one stage event |
| [examples/stage-events.jsonl](examples/stage-events.jsonl) | One delivery: a failed AS2 attempt, a retry, transport and business ACKs |

The example is synthetic. The retry (`T-1002`) gets the business ACK; the failed
first attempt (`T-1001`) does not, which is requirement R5 in practice. The
validated stage reports a key 21 days from expiry, which requirement R8 surfaces
as an early warning.
