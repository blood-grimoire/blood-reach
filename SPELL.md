# Blood Reach — the spell

**Status:** Cast

## Purpose

The spell fetches one URL with a bounded HTTP GET. The spell runs the Communion chain in order. Blood Vessel's parse validates the URL. Blood Gate's policy judges the destination. The policy then configures the transport itself. `pkg/http` carries the request. A response limit binds the body at the wire. The spell is the first Communion spell that fetches, and the chain is the point: no fetch happens before the judge has spoken.

## Stance

- **Stance:** Open — Local.
- **Declared capabilities:** the first-party `pkg/http` package declares Clock, Fs, Net, Process, Random, and Scheduler. This spell's own source adds an Fs read of the policy file and Stdio. The declared set is wide because the package's set is wide. The fact is reported, not hidden.
- **Enforced restriction:** two mechanisms bind this spell, and each is named. The Gate judgement runs before any request is built, and a DENY ends the run with no wire contact. The transport configuration comes from the same policy file: the policy's `allow_http` and `allow_private` values become the `ClientFetchConfig`, so the client refuses what the judge refused, by construction. The response limit is enforced by `pkg/http` while the body arrives, not counted after the fact.
- **Stated plainly:** the spell's own code reads only the policy file named in its first argument and fetches only the URL named in its second. Those are disciplines of this spell's code. The capability grant itself is the wide one above, and no narrower grant is claimed.

## Protocol

Usage: `blood_reach <policy-file> <url> [max-bytes]`. The limit defaults to 65536 bytes.

- `FETCHED status=<s> bytes=<n> fnv1a64=<d> url=<u>`, then the body verbatim (lossy UTF-8). Exit 0. A status is reported, never judged. A 404 is a fetched response like any other.
- `DENY rule=<rule> url=<u>` — the Blood Gate verdict, verbatim. Exit 1. No request was built.
- `EXCEEDED limit=<max> len=<n> url=<u>`. Exit 1. The body passed the limit at the wire, and no body is printed. `len` is the byte count `pkg/http` reports in its `BodyTooLarge` error (the variant's `seen` field).
- `FETCH_ERROR url=<u>`. Exit 1. The transport failed for any other reason.
- `POLICY_ERROR line=<n>`, `POLICY_ERROR file=<path>`. Exit 2. The policy is malformed or unreadable, exactly as Blood Gate reports it.
- `REACH_ERROR usage`, `REACH_ERROR max_bytes=<arg>`. Exit 2.
- `REACH_ERROR max_bytes=<arg> ceiling=1048576`. Exit 2. The limit argument stands past the operator ceiling. No request was built.

## The operator ceiling

The limit belongs to the operator, not the caller. The SOL audit named the old shape as finding BG-05: the caller set the response limit, and the parser accepted enormous values. A caller could expand its own resource allowance.

The ceiling now stands compiled into the spell: `OPERATOR_MAX`, 1 MiB. The value is the house number. Blood Measure caps at 1 MiB. The spellbook MCP caps a run at 1 MiB. A caller may request a smaller limit, and the request stands. A caller who requests a larger limit is refused with the ceiling named, before the Gate judgement and before the wire. The spell never clamps an over-ceiling request down and serves it in silence: the refusal is the honest shape, and the ceiling prints in the verdict. The operator changes the ceiling by changing the constant and rebuilding. No argument reaches past it.

The digest is FNV-1a 64 over the response body. The digest is a checksum. The digest is not a cryptographic hash.

## The policy is the config

One document speaks for both the judge and the client. A policy that denies cleartext also builds a client that refuses cleartext. A policy that admits private addresses also builds a client that dials them. The two readers of the policy cannot drift apart, because they read the same parsed policy in the same run.

## Limits

One URL per run. One GET per run. The response body is held in memory and printed whole. The request timeout is 20 seconds. The response limit defaults to 65536 bytes and never exceeds the operator ceiling of 1 MiB. Plain HTTP only: this chapter names no https host, and `pkg/tls` stays unaudited and unused.

## Failure modes

- A denied destination earns no wire contact. The denial is the whole output.
- A body past the limit earns EXCEEDED and no body. The spell never prints a truncated body as if it were whole.
- A transport failure earns FETCH_ERROR. The spell never retries on its own.

## Communion battery

This spell speaks to COM-03 (destination policy), COM-06 (resource limits), and COM-11 (execution evidence). This chapter marks no COM gate passed. The battery stands 0/12 until a dedicated qualification run.
