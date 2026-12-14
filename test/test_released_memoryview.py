# SPDX-License-Identifier: MPL-2.0
# Regression tests for CVE-2026-111189 (GHSA-xx49-6mph-j9xm).
# test_released_memoryview_is_rejected is from Trail of Bits' meteorjson
# (test/test_issue24.py, commit 20b2e23b1429463a8469577e8773c74d019c3e9f),
# with the module name changed to orjson.

import subprocess
import sys

import pytest

import orjson


def test_released_memoryview_is_rejected():
    code = """
import mmap
import orjson

mapping = mmap.mmap(-1, mmap.PAGESIZE)
mapping[:3] = b'[1]'
view = memoryview(mapping)[:3]
view.release()
mapping.close()
try:
    orjson.loads(view)
except orjson.JSONDecodeError:
    pass
else:
    raise AssertionError('released memoryview accepted')
"""
    result = subprocess.run([sys.executable, "-c", code], check=False)
    assert result.returncode == 0, result.returncode


def test_released_memoryview_of_live_buffer_is_rejected():
    # The exporter is still alive, so reading it would not crash, but a
    # released view must be refused like every other memoryview operation.
    data = bytearray(b'{"a":1}')
    view = memoryview(data)
    assert orjson.loads(view) == {"a": 1}
    view.release()
    with pytest.raises(orjson.JSONDecodeError) as exc:
        orjson.loads(view)
    assert "released memoryview" in str(exc.value)
    with pytest.raises(ValueError):
        orjson.loads(view)


def test_memoryview_slice_of_released_parent():
    data = b'{"a":1}'
    parent = memoryview(data)
    child = parent[:]
    parent.release()
    # Releasing the parent does not release a view made from it.
    assert orjson.loads(child) == {"a": 1}
    child.release()
    with pytest.raises(orjson.JSONDecodeError):
        orjson.loads(child)
