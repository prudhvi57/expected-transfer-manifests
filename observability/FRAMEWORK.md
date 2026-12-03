# Transfer Observability Framework for Cross-Organization File Exchange

Version 0.1 (draft), published 2026-12-03.
Author: Prudhvi Raj Katragadda, Independent Researcher.

Status: draft framework from this project. It is not an IEEE, NIST or IETF
standard and is not endorsed by any standards body. It is offered as input to
public work on DevOps observability, including IEEE P2675.2. The words MUST,
SHOULD and MAY describe this framework's own requirements only.

## 1. Problem

Enterprises exchange scheduled files with trading partners over SFTP, FTPS, AS2,
HTTPS and Connect:Direct style protocols. A single business delivery often
crosses several hops: an edge gateway, a core MFT platform, a cloud connector,
and the partner's own system. Each product logs in its own format, and the
partner side is not observable at all.

Three kinds of failure stay hidden in this setup:

1. Silent absence. A file that never arrives produces no error event anywhere.
2. Transport success without business success. A protocol receipt or MDN says
   bytes were received, not that the partner processed them.
3. Slow expiry. PGP keys and certificates expire on their own schedule and
   break transfers on a date nobody was watching.

Most monitoring today watches transport errors per product. It cannot answer
the business question: did every expected file reach its partner and get
accepted on time?

## 2. Principles

| # | Principle | Meaning |
|---|---|---|
| P1 | Expectation first | Observability starts from a declared expectation of what should happen and when, not only from events that did happen. |
| P2 | Business outcome over transport outcome | A transfer is complete only when the configured business acknowledgment arrives. A transport receipt never counts as one. |
| P3 | Metadata only | No payloads, no secrets and no raw filenames are required. Identifiers MAY be pseudonymous. |
| P4 | One identity across hops | Every hop reports the same transfer identity so one delivery can be followed end to end. |
| P5 | Vendor neutral | Fields describe roles and stages, not product names. Any MFT product can map to them. |
| P6 | Crypto health is telemetry | Key and certificate expiry are measured like any other signal, before they cause a failure. |
| P7 | Watch the watcher | The system MUST tell "no file arrived" apart from "no data was collected". |

## 3. Reference model

A delivery moves through ordered stages. Every hop emits one stage event per
stage it performs.

| Stage | Emitted by | Meaning |
|---|---|---|
| `expected` | Manifest evaluator | An occurrence is due (from an Expected Transfer Manifest) |
| `received` | Inbound gateway or MFT core | Bytes accepted from the sender |
| `validated` | MFT core | Integrity checked; decryption and signature verification done |
| `routed` | MFT core | Destination chosen by routing rules |
| `delivered` | Outbound hop | Bytes accepted by the next hop or partner |
| `transport_ack` | Outbound hop | Protocol level receipt (for example an AS2 MDN) |
| `business_ack` | Partner or ACK processor | Partner confirms the business milestone (for example an EDI 997 or 999, or an application reply) |

Within one organization, stages of one delivery SHOULD be linked as spans of a
single trace. Across organizations a trace context cannot travel inside a file,
so correlation uses the shared `mft.transfer.id` and the ACK reference instead
(OpenTelemetry span links are a good fit).

## 4. Common attributes

Every stage event carries these attributes. The `mft.` prefix is a proposal
from this framework. These names are not registered OpenTelemetry semantic
conventions.

| Attribute | Type | Req. | Meaning |
|---|---|---|---|
| `mft.transfer.id` | string | MUST | Identity of one delivery attempt, the same on every hop |
| `mft.feed.id` | string | MUST | Scheduled feed, as declared in the manifest |
| `mft.partner.id` | string | MUST | Trading partner identifier (may be pseudonymous) |
| `mft.occurrence.id` | string | MUST | Scheduled local date of the occurrence, YYYY-MM-DD |
| `mft.stage` | enum | MUST | One of the stages in section 3 |
| `mft.status` | enum | MUST | `success` or `failed` |
| `mft.hop.role` | enum | MUST | `edge_gateway`, `core`, `cloud_connector`, `partner`, `evaluator` |
| `mft.direction` | enum | SHOULD | `inbound` or `outbound` |
| `mft.protocol` | enum | SHOULD | `sftp`, `ftps`, `as2`, `https`, `cd`, `other` |
| `mft.bytes` | integer | SHOULD | Size in bytes |
| `mft.checksum.algorithm` | string | MAY | For example `sha256` |
| `mft.checksum.match` | boolean | MAY | Whether the checksum matched the sender's value |
| `mft.crypto.operation` | enum | MAY | `encrypt`, `decrypt`, `sign`, `verify` |
| `mft.crypto.key.id` | string | MAY | Short key fingerprint or certificate serial, never key material |
| `mft.crypto.key.days_to_expiry` | integer | MAY | Days until that key or certificate expires |
| `mft.ack.ref` | string | MAY | On `business_ack` and `transport_ack`: the `mft.transfer.id` it confirms |
| `mft.error.class` | enum | MAY | On failures: `auth`, `crypto`, `network`, `partner_unavailable`, `validation`, `routing`, `other` |

Machine readable form: [stage-event.schema.json](stage-event.schema.json).
Example: [examples/stage-events.jsonl](examples/stage-events.jsonl).

## 5. Signals

### 5.1 Metrics

| Metric | Type | Labels | Answers |
|---|---|---|---|
| `mft.occurrences.expected` | counter | feed, partner | How many deliveries were due |
| `mft.findings` | counter | feed, partner, finding | Count of `MISSING_FILE`, `LATE_FILE`, `MISSING_ACK`, `LATE_ACK` (ETM findings) |
| `mft.transfer.failures` | counter | partner, hop.role, error.class | Where and why transfers fail |
| `mft.stage.duration` | histogram | stage, hop.role | Time spent between stages |
| `mft.ack.wait` | histogram | partner | Time from delivery to business ACK |
| `mft.crypto.expiring` | gauge | partner, kind | Keys and certificates expiring within 30 days |
| `mft.collector.lag` | gauge | hop.role, source | Age of the newest event from each collector |

### 5.2 Logs and traces

Each stage event is one structured log record with the attributes above.
Within an organization the same record MAY also be a span event or span.

## 6. Service level indicators

| SLI | Definition | Example objective |
|---|---|---|
| On time delivery | Occurrences delivered by their deadline / occurrences expected | 99.5% per partner per month |
| Business completion | Occurrences with a qualifying business ACK by its deadline / occurrences delivered | 99% per partner per month |
| Detection latency | Time from a missed deadline to an alert | Under 15 minutes |
| Expiry lead time | Days of warning before a key or certificate expires | At least 30 days |
| Observation coverage | Minutes with fresh data from every collector / total minutes | 99.9% |

The objectives are examples only. Each organization sets its own.

## 7. Requirements

A conforming implementation:

- R1 MUST declare expected deliveries in a machine readable manifest (for
  example ETM 1.0) and evaluate them against stage events.
- R2 MUST raise a finding when an expected file is absent at its deadline,
  even if no error was logged anywhere.
- R3 MUST NOT treat a transport receipt as a business acknowledgment.
- R4 MUST carry the same `mft.transfer.id` on every hop of a delivery.
- R5 MUST correlate a business ACK to the delivery it confirms by reference,
  not by time window alone.
- R6 MUST NOT require payloads, secrets or private key material.
- R7 MUST report collector gaps separately from delivery findings, so a
  monitoring outage is not reported as a missing file.
- R8 SHOULD report days to expiry for every key and certificate in use.
- R9 SHOULD export metrics and logs in an open format such as OpenTelemetry.
- R10 SHOULD give each finding a human readable explanation naming the
  deadline and the events used.
- R11 MAY pseudonymize partner and feed identifiers.

## 8. Maturity levels

| Level | Name | What exists |
|---|---|---|
| L0 | Per product logs | Each product logs on its own. Failures are found by partners calling. |
| L1 | Error alerting | Transport errors alert. Silent absence is still invisible. |
| L2 | Expectation aware | Manifests exist. Missing and late files raise findings (R1, R2, R7). |
| L3 | Business complete | Business ACKs are correlated. Crypto expiry is tracked (R3 to R5, R8). |
| L4 | End to end | One identity across all hops, open telemetry export, SLOs reviewed with partners (all requirements). |

## 9. Relation to existing work

- Expected Transfer Manifests 1.0 in this repository supplies the manifest,
  the deadline rules and the four findings used in sections 5 to 7.
  DOI: [10.5281/zenodo.23751848](https://doi.org/10.5281/zenodo.23751848).
- The author's paper on PGP key rotation at scale (accepted at ETIC 2026)
  motivates principle P6 and requirement R8.
- IEEE 2675-2021 covers DevOps for reliable and secure systems. This
  framework is a domain profile for file exchange that could inform the
  observability work in P2675.2.
- OpenTelemetry supplies the signal model (traces, metrics, logs). The `mft.`
  attributes above are a proposal, not part of its conventions.

## 10. Limitations and open questions

- Version 0.1 is a design proposal. It has a schema and examples, but it has
  not been validated on production traffic.
- Partner side stages depend on what partners choose to send back.
- Mapping guides for specific MFT products are not included.
- Open: should `business_ack` carry the ACK type (997, 999, application)
  as its own field?
- Open: how should one transfer id be kept when a file is split or merged
  on the way?

Feedback is welcome through issues in this repository.

Parts of this document were drafted with AI assistance and reviewed by the author.
