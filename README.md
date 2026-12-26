<p align="center"><img src="assets/logo.png" alt="Blood Reach" width="280"></p>

# Blood Reach

**Status:** ✅ CAST — built and verified 2026-12-25
**Stance:** Open — Local. **Capabilities:** the first-party `pkg/http` package's declared set (`Clock`, `Fs`, `Net`, `Process`, `Random`, `Scheduler`) plus this spell's own `Fs` read of the policy file and `Stdio`.
**Writing:** Communion (second batch). Reach speaks to COM-03, COM-06, and COM-11. No COM gate is marked passed by this chapter; the battery stands 0/12.

A bounded HTTP GET, and the first Communion spell that fetches. The spell runs the chain in order: Blood Vessel's parse validates the URL, Blood Gate's policy judges the destination, the policy itself becomes the transport configuration, and `pkg/http` carries the request under a response limit enforced at the wire.

## The chain is the point

One policy document speaks for both the judge and the client. The parsed policy's `allow_http` and `allow_private` values become the `ClientFetchConfig` in the same run, so the client refuses what the judge refused — the two cannot drift apart. A DENY prints the Gate verdict verbatim and ends the run: no request is built, and nothing touches the wire.

## Protocol

```
$ blood_reach fixtures/policy-lab.txt http://127.0.0.1:8797/hello
FETCHED status=200 bytes=23 fnv1a64=13309700358235359949 url=http://127.0.0.1:8797/hello
Hello from Blood Mock.

$ blood_reach fixtures/policy-deny.txt http://127.0.0.1:8797/hello
DENY rule=cleartext_http url=http://127.0.0.1:8797/hello

$ blood_reach fixtures/policy-lab.txt http://127.0.0.1:8797/big 100
EXCEEDED limit=100 len=3001 url=http://127.0.0.1:8797/big
```

A status is reported, never judged: a 404 is a fetched response like any other. The digest is FNV-1a 64, a checksum and not a cryptographic hash. The full verdict set and failure modes stand in [SPELL.md](SPELL.md).

## Caller

`reach.py` is the independent cross-check. It ports the Gate judge and the digest to Python, starts the court's Blood Mock, and compares the Blood binary's stdout and exit code byte for byte across four cases: allow, deny-before-wire, a missing path earning its 404, and a body past the limit earning EXCEEDED.

- `python3 reach.py check` — every line must read AGREE

## Receipts (2026-12-25)

- `blood check` ok · `blood lint` 0 findings · `blood test` **4/4** (FNV-1a 64 vectors, the Gate chain's verdicts, the receipt line, limit parsing)
- Binary: `blood_reach`, 1,766,400 bytes, native ELF
- Live run against Blood Mock on loopback: `/hello` → FETCHED 200 with the exact body and the digest the cross-check predicts; the denying policy → `DENY rule=cleartext_http`, exit 1, no wire contact while the same server answers under the lab policy; `/missing` → FETCHED 404 with Mock's deterministic body; `/big` at limit 100 → `EXCEEDED limit=100 len=3001`, exit 1, no body printed
- Cross-check: `reach.py check` — **AGREE** on all four cases

## Repair — BG-05, the operator ceiling (2026-12-25)

The SOL audit found that the caller set the response limit and the parser accepted enormous values. A caller could expand its own resource allowance. The ceiling now stands compiled into the spell: 1 MiB, the house number (Blood Measure's cap, the spellbook MCP's run cap). A request at or below the ceiling stands. A request past it earns `REACH_ERROR max_bytes=<arg> ceiling=1048576`, exit 2, before the wire. The spell refuses; it never clamps in silence.

Post-repair receipts: `blood check` ok · `blood lint` 0 findings · `blood test` **5/5** (a ceiling test added) · binary 1,766,784 bytes · cross-check **AGREE** on all seven cases (the original four, plus an over-ceiling refusal, a huge-limit refusal, and an at-ceiling fetch honored whole).

## The law

Blood is early pre-alpha: no backward compatibility before 1.0, an ownership checker with known gaps, unaudited cryptography/TLS. Everything in this org is **laboratory work** — no keys, no payments, no production. Reach fetches plain HTTP only, one bounded GET per run, behind a policy that spoke first. Claims are only what the receipts show.
