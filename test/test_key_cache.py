# SPDX-License-Identifier: (Apache-2.0 OR MIT)
# Regression tests for CVE-2026-111182 (GHSA-8w9h-qcf8-jg86).
# test_dict_colliding_key_hashes is from Trail of Bits' meteorjson
# (test/test_dict.py, commit 12458e50320a5b0c2fdb5f54a5577dd4bb482d10).

import json

import orjson


def test_dict_colliding_key_hashes():
    # These two keys have the same XXH3-64 hash, the key cache hash of
    # orjson 3.10.6 and later. This release hashes keys with a per-process
    # seeded aHash, so here the test checks that distinct keys stay distinct.
    a = bytes.fromhex(
        "e8beac3920044b3e2d41412cf481ad9c6162636465666768696a6b6c6d6e6f70"
    ).decode()
    b = bytes.fromhex(
        "e9beac3920044b3e2c41412cf481ad9c6162636465666768696a6b6c6d6e6f70"
    ).decode()

    expected = {a: 1, b: 2}
    assert orjson.loads(json.dumps(expected).encode()) == expected
    assert orjson.loads(json.dumps({a: 1}).encode()) == {a: 1}
    assert orjson.loads(json.dumps({b: 2}).encode()) == {b: 2}


def test_dict_keys_survive_cache_churn():
    # More distinct cacheable keys (64 bytes or shorter) than cache slots,
    # ASCII and not, decoded repeatedly: every key must come back as itself.
    keys = []
    for i in range(2048):
        keys.append("k%d" % i)
        keys.append("é%d" % i)
        keys.append("\U0001f408%d" % i)
        keys.append(("x%d" % i).rjust(64, "x"))
        keys.append(("y%d" % i).rjust(65, "y"))
    for _ in range(2):
        for start in range(0, len(keys), 97):
            chunk = keys[start : start + 97]
            expected = {key: n for n, key in enumerate(chunk)}
            assert orjson.loads(json.dumps(expected)) == expected
            assert list(orjson.loads(json.dumps(expected))) == chunk
