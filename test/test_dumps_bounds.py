# SPDX-License-Identifier: (Apache-2.0 OR MIT)
"""Regression tests for the dumps() heap buffer overflows disclosed in
December 2026: CVE-2026-120505 and CVE-2026-120506 (closing brackets of
nested arrays, GHSA-x24x-6cph-g679; and NumpyF64Array reserving 8 bytes
per float64 in 3.12 and later, CERT/CC VU#691395), CVE-2026-111186
(strings using up the space reserved for a list's numbers in 3.12 and
later, GHSA-gxwc-9pfr-x84p), and CVE-2025-67221 (closing braces of
nested objects, fixed upstream in 3.11.6).

They do not affect this release: its writer checks the remaining capacity
on every write and grows the buffer when needed. These tests serialize
the payloads that overflow the affected releases in a child process with
PYTHONMALLOC=debug, which aborts when a write past the end of a buffer is
found on resize or free, and compare the output with the json module.
"""

import os
import subprocess
import sys

import pytest

try:
    import numpy
except ImportError:
    numpy = None

COMMON = r"""
import json, sys
import orjson

def check(obj, expected, option=0):
    out = orjson.dumps(obj, option=option)
    assert json.loads(out) == expected, len(out)

def nest(x, depth):
    for _ in range(depth - 1):
        x = [x]
    return x

def max_depth(make):
    for depth in range(260, 0, -1):
        try:
            orjson.dumps(make(depth))
            return depth
        except orjson.JSONEncodeError:
            pass
"""

CASES = {
    # orjson 3.10.6 to 3.11.x: up to 254 unchecked "]" after the last value.
    "nested_lists": r"""
d = max_depth(lambda depth: nest([1], depth))
assert d >= 250, d
for n in range(1, 2500):
    obj = nest([1] * n, d)
    check(obj, json.loads(json.dumps(obj)))
for n in range(1, 400):
    obj = nest([1] * n, d)
    check(obj, json.loads(json.dumps(obj)), orjson.OPT_INDENT_2)
""",
    # orjson before 3.11.6: the same for "}".
    "nested_dicts": r"""
def make(depth, n=1):
    x = {"k": [1] * n}
    for _ in range(depth - 2):
        x = {"k": x}
    return x
d = max_depth(make)
assert d >= 250, d
for n in range(1, 2500):
    obj = make(d, n)
    check(obj, json.loads(json.dumps(obj)))
""",
    # orjson 3.12 and later: strings longer than a list item's share of the
    # list's reservation, then numbers written without a capacity check.
    "str_then_num": r"""
d = max_depth(lambda depth: nest([1], depth))
# (string length, string count): orjson 3.13.0 overflows first at
# (300, 100) with 86 numbers, and nested at (200, 150) with 60 numbers.
for slen, nstr, nested in ((300, 100, False), (200, 150, True), (150, 300, True), (400, 600, False), (150, 1200, False)):
    for nnum in range(1, 2 * nstr, max(1, nstr // 150)):
        flat = ["a" * slen] * nstr + [-2.2250738585072014e-308] * nnum
        check(flat, json.loads(json.dumps(flat)))
        if nested:
            obj = nest(flat, d)
            check(obj, json.loads(json.dumps(obj)))
""",
    # orjson 3.12 and later: NumpyF64Array reserved 8 bytes per element.
    "numpy_f64": r"""
import numpy
value = -numpy.finfo(numpy.float64).tiny
for n in list(range(1, 3000)) + list(range(3000, 40000, 7)):
    array = numpy.full(n, value)
    check(array, array.tolist(), orjson.OPT_SERIALIZE_NUMPY)
for n in range(1, 3000, 3):
    array = numpy.full(n, value)
    check(array, array.tolist(), orjson.OPT_SERIALIZE_NUMPY | orjson.OPT_INDENT_2)
array = numpy.full((4, 5, 6), value)
check(array, array.tolist(), orjson.OPT_SERIALIZE_NUMPY)
""",
}


@pytest.mark.parametrize("case", sorted(CASES))
def test_dumps_does_not_write_past_buffer(case):
    if case == "numpy_f64" and numpy is None:
        pytest.skip("numpy is not installed")
    env = dict(os.environ, PYTHONMALLOC="debug")
    result = subprocess.run(
        [sys.executable, "-c", COMMON + CASES[case]],
        env=env,
        capture_output=True,
        text=True,
        timeout=600,
        check=False,
    )
    assert result.returncode == 0, (result.returncode, result.stderr[-2000:])
