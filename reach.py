#!/usr/bin/env python3
"""Independent cross-check for Blood Reach.

A second implementation of the whole chain in Python: the Gate policy
judge, the FNV-1a 64 digest, and the verdict lines. It starts the court's
Blood Mock, runs the Blood binary through four cases (allow, deny,
missing, exceeded), and compares stdout and exit code byte for byte.

Usage: python3 reach.py check
Every line must read AGREE.
"""

import json
import os
import subprocess
import sys
import time
import urllib.request
import urllib.error

HERE = os.path.dirname(os.path.abspath(__file__))
MOCK = os.path.join(HERE, "..", "blood-mock", "blood_mock")
REACH = os.path.join(HERE, "blood_reach")
PORT = 8797


def fnv1a64(data: bytes) -> int:
    h = 14695981039346656037
    for b in data:
        h = ((h ^ b) * 1099511628211) % (1 << 64)
    return h


# --- the Gate judge, ported -------------------------------------------------

def parse_policy(text):
    pol = {"schemes": [], "hosts": [], "ports": [], "allow_http": False,
           "allow_private": False, "error_line": 0}
    for i, raw in enumerate(text.splitlines()):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        sp = line.find(" ")
        if sp < 0:
            pol["error_line"] = i + 1
            return pol
        directive, value = line[:sp], line[sp + 1:].strip()
        if directive == "scheme":
            pol["schemes"].append(value.lower())
        elif directive == "host":
            pol["hosts"].append(value.lower())
        elif directive == "port":
            pol["ports"].append(int(value))
        elif directive in ("allow_http", "allow_private"):
            pol[directive] = value == "true"
        else:
            pol["error_line"] = i + 1
            return pol
    if not pol["schemes"]:
        pol["schemes"] = ["https"]
    return pol


def is_private(host, bracketed):
    if bracketed:
        return host in ("::1", "::") or host.startswith(("fe8", "fe9", "fea", "feb", "fc", "fd"))
    if host == "localhost":
        return True
    parts = host.split(".")
    if len(parts) == 4 and all(p.isdigit() and int(p) <= 255 for p in parts):
        a, b = int(parts[0]), int(parts[1])
        return (a in (0, 10, 127) or (a == 172 and 16 <= b <= 31)
                or (a == 192 and b == 168) or (a == 169 and b == 254)
                or (a == 100 and 64 <= b <= 127))
    return False


def host_matches(pat, host):
    if pat == "*" or pat == host:
        return True
    if pat.startswith("*."):
        suffix = pat[1:]
        return len(host) > len(suffix) and host.endswith(suffix)
    return False


def judge(pol, url):
    # The corpus in this check uses only well-formed URLs; the Blood side
    # owns the Vessel validation verdicts (proven by blood-vessel and
    # blood-gate). This port covers the policy rules for valid URLs.
    scheme, rest = url.split("://", 1)
    scheme = scheme.lower()
    authority = rest.split("/")[0].split("?")[0]
    bracketed = authority.startswith("[")
    if bracketed:
        host = authority[1:authority.index("]")].lower()
        behind = authority[authority.index("]") + 1:]
        port = int(behind[1:]) if behind else None
    elif ":" in authority:
        host, p = authority.rsplit(":", 1)
        host, port = host.lower(), int(p)
    else:
        host, port = authority.lower(), None
    if scheme == "http" and not pol["allow_http"]:
        return f"DENY rule=cleartext_http url={url}"
    if scheme not in pol["schemes"]:
        return f"DENY rule=scheme_not_allowed url={url}"
    if is_private(host, bracketed) and not pol["allow_private"]:
        return f"DENY rule=private_address url={url}"
    if pol["ports"]:
        eff = port if port is not None else (80 if scheme == "http" else 443 if scheme == "https" else 0)
        if eff not in pol["ports"]:
            return f"DENY rule=port_not_allowed url={url}"
    if any(host_matches(p, host) for p in pol["hosts"]):
        return f"ALLOW url={url}"
    return f"DENY rule=host_not_allowed url={url}"


# --- the check ---------------------------------------------------------------

def expected_fetched(url):
    try:
        with urllib.request.urlopen(url) as resp:
            body = resp.read()
            status = resp.status
    except urllib.error.HTTPError as e:
        body = e.read()
        status = e.code
    head = f"FETCHED status={status} bytes={len(body)} fnv1a64={fnv1a64(body)} url={url}\n"
    return head + body.decode("utf-8", "replace"), 0


def run_case(name, args, expected_out, expected_code):
    proc = subprocess.run([REACH] + args, capture_output=True, text=True, timeout=30)
    ok = proc.stdout == expected_out and proc.returncode == expected_code
    print(f"{'AGREE' if ok else 'DISAGREE'} {name}")
    if not ok:
        print(f"  expected exit={expected_code} got {proc.returncode}")
        print(f"  expected stdout={expected_out!r}")
        print(f"  actual   stdout={proc.stdout!r}")
        if proc.stderr:
            print(f"  stderr={proc.stderr!r}")
    return ok


def main():
    if len(sys.argv) != 2 or sys.argv[1] != "check":
        print("usage: python3 reach.py check")
        return 2
    fixtures = json.load(open(os.path.join(HERE, "fixtures", "mock.json")))
    bodies = {r["path"]: r["body"].encode() for r in fixtures["routes"]}
    lab = parse_policy(open(os.path.join(HERE, "fixtures", "policy-lab.txt")).read())
    deny = parse_policy(open(os.path.join(HERE, "fixtures", "policy-deny.txt")).read())

    server = subprocess.Popen([MOCK, os.path.join(HERE, "fixtures", "mock.json"), str(PORT)],
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    try:
        line = server.stdout.readline().strip()
        assert line == f"MOCK listening on 127.0.0.1:{PORT} fixtures=2", line
        time.sleep(0.2)
        results = []
        url = f"http://127.0.0.1:{PORT}/hello"
        assert judge(lab, url).startswith("ALLOW")
        exp, code = expected_fetched(url)
        results.append(run_case("allow /hello", ["fixtures/policy-lab.txt", url], exp, code))
        assert judge(deny, url) == f"DENY rule=cleartext_http url={url}"
        results.append(run_case("deny before wire", ["fixtures/policy-deny.txt", url],
                                  f"DENY rule=cleartext_http url={url}\n", 1))
        url404 = f"http://127.0.0.1:{PORT}/missing"
        exp, code = expected_fetched(url404)
        results.append(run_case("missing earns 404", ["fixtures/policy-lab.txt", url404], exp, code))
        big = bodies["/big"]
        urlbig = f"http://127.0.0.1:{PORT}/big"
        results.append(run_case("exceeded at the wire", ["fixtures/policy-lab.txt", urlbig, "100"],
                                  f"EXCEEDED limit=100 len={len(big)} url={urlbig}\n", 1))
        # BG-05: the operator ceiling binds. A request past the
        # ceiling refuses before the wire, with the ceiling named;
        # a request at the ceiling is honored whole.
        results.append(run_case("over-ceiling limit refused", ["fixtures/policy-lab.txt", url, "2097152"],
                                  "REACH_ERROR max_bytes=2097152 ceiling=1048576\n", 2))
        results.append(run_case("huge limit refused", ["fixtures/policy-lab.txt", url, "99999999999999999999999999"],
                                  "REACH_ERROR max_bytes=99999999999999999999999999 ceiling=1048576\n", 2))
        exp, code = expected_fetched(url)
        results.append(run_case("at-ceiling limit honored", ["fixtures/policy-lab.txt", url, "1048576"], exp, code))
        return 0 if all(results) else 1
    finally:
        server.kill()


if __name__ == "__main__":
    sys.exit(main())
