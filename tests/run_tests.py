#!/usr/bin/env python3
"""Self-test for savirest.py:  python3 tests/run_tests.py"""
import json
import os
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SR = os.path.join(ROOT, "scripts", "savirest.py")
FX = os.path.join(ROOT, "tests", "fixtures")
TPL = os.path.join(ROOT, "templates")
failures = []


def run(*args):
    p = subprocess.run([sys.executable, SR] + list(args), capture_output=True, text=True, encoding="utf-8")
    return p.returncode, p.stdout + p.stderr


def findings(*args):
    code, out = run("validate", "--json", *args)
    return code, json.loads(out)


def expect(cond, msg):
    if not cond:
        failures.append(msg)
    print(("PASS " if cond else "FAIL ") + msg)


# 1. every template is error-free
for f in sorted(os.listdir(TPL)):
    code, r = findings(os.path.join(TPL, f))
    expect(code == 0 and r["errors"] == 0, "template %s has no errors" % f)

# 2. pack(unpack(x)) is semantically identical for every template
for f in sorted(os.listdir(TPL)):
    src = os.path.join(TPL, f)
    with tempfile.TemporaryDirectory() as d:
        u, p = os.path.join(d, "u.json"), os.path.join(d, "p.json")
        run("format", "--unpack-params", src, "-o", u)
        run("format", "--pack-params", u, "-o", p)
        a, b = json.load(open(src)), json.load(open(p))

        def norm(o):
            if isinstance(o, dict):
                return {k: (json.loads(v) if k == "httpParams" and isinstance(v, str) and v[:1] in "{[" else norm(v))
                        for k, v in o.items()}
            return [norm(x) for x in o] if isinstance(o, list) else o
        expect(norm(a) == norm(b), "pack/unpack round-trip %s" % f)

# 3. known-bad fixtures report the expected problems
CASES = {
    "bad-connection.json": ["did you mean 'expiryError'", "maxRefreshTryCount", "authError should be a list",
                            "should be a number", "tokenType should be 'Bearer'"],
    "bad-import-account-ent.json": ["SequentialAndIterative", "is not defined in ConnectionJSON", "Malformed URL",
                                    "~#~", "Unknown data type 'string'", "keyField 'accountId' is not mapped",
                                    "pageSizeParam", "colsToPropsMap'?", "Hard-coded credential",
                                    "Decimal accountThresholdValue", "entitlement_value", "completeResponseMap"],
    "bad-create-account.json": ["runs later", "Unterminated binding", "should start with a call name",
                                "not valid JSON", "user.firstname", "2014"],
}
conn = os.path.join(FX, "bad-connection.json")
for f, needles in CASES.items():
    code, r = findings("-c", conn, os.path.join(FX, f))
    text = " ".join(i["message"] + " " + (i.get("hint") or "") for i in r["findings"])
    for n in needles:
        expect(n in text, "%s reports %r" % (f, n))

code, out = run("validate", os.path.join(FX, "bad-syntax.json"))
expect(code == 2 and "--repair fixes it" in out, "syntax error is explained and repair is suggested")
code, r = findings("--repair", os.path.join(FX, "bad-syntax.json"))
expect(any("Duplicate key 'name'" in i["message"] for i in r["findings"]), "repair then duplicate-key detection")

print("\n%d failure(s)" % len(failures))
sys.exit(1 if failures else 0)
