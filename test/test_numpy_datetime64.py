# SPDX-License-Identifier: (Apache-2.0 OR MIT)
"""numpy.datetime64 values that 3.6.6 could not represent aborted the process
(a Rust panic, and the release profile aborts on panic), or wrapped around to
a wrong date. They raise JSONEncodeError now."""

import pytest

import orjson

try:
    import numpy
except ImportError:
    numpy = None

pytestmark = pytest.mark.skipif(numpy is None, reason="numpy is not installed")

NUM = orjson.OPT_SERIALIZE_NUMPY
I64_MAX = 2**63 - 1


def dt64(unit, value):
    return numpy.array([value], dtype="int64").view(f"datetime64[{unit}]")


def dumps(obj, option=0):
    return orjson.dumps(obj, option=NUM | option)


@pytest.mark.parametrize("unit", ["Y", "M", "W", "D", "h", "m", "s", "ms", "us", "ns"])
def test_nat_raises(unit):
    array = numpy.array(["NaT"], dtype=f"datetime64[{unit}]")
    for obj in (array, array[0], [array[0]], array.reshape(1, 1), {"a": array}):
        with pytest.raises(orjson.JSONEncodeError):
            dumps(obj)


def test_nat_among_valid_values_raises():
    array = numpy.array(["2026-12-14", "NaT", "1969-07-20"], dtype="datetime64[D]")
    with pytest.raises(orjson.JSONEncodeError, match="unrepresentable"):
        dumps(array)
    with pytest.raises(orjson.JSONEncodeError, match="unrepresentable"):
        dumps(array.reshape(3, 1))
    assert dumps(array[[0, 2]]) == b'["2026-12-14T00:00:00","1969-07-20T00:00:00"]'


@pytest.mark.parametrize("unit", ["2s", "10ms", "3D", "15m", "2Y", "6M"])
def test_multiple_of_unit_raises(unit):
    array = numpy.array([1], dtype="int64").view(f"datetime64[{unit}]")
    for obj in (array, array[0], array.reshape(1, 1)):
        with pytest.raises(orjson.JSONEncodeError, match="unsupported"):
            dumps(obj)


@pytest.mark.parametrize(
    "unit,value",
    [
        ("Y", 8030),  # 10000
        ("Y", -1971),  # -1
        ("Y", 260174),  # beyond chrono's range
        ("Y", I64_MAX),
        ("M", 96360),  # 10000-01
        ("M", -23641),  # -0001-12
        ("W", 418986),
        ("W", I64_MAX // 2),  # overflowed to 1969-12-25 in 3.6.6
        ("D", 2932897),  # 10000-01-01
        ("D", -719529),  # -0001-12-31
        ("D", 96_000_000),
        ("h", 2**40),
        ("m", 2**45),
        ("s", 253402300800),  # 10000-01-01T00:00:00
        ("s", -62167219201),
        ("s", I64_MAX),
        ("ms", 253402300800000),
        ("ms", 8_300_000_000_000_000),
        ("us", 253402300800000000),
        ("us", I64_MAX),
    ],
)
def test_out_of_range_raises(unit, value):
    array = dt64(unit, value)
    for obj in (array, array[0], array.reshape(1, 1)):
        with pytest.raises(orjson.JSONEncodeError, match="unrepresentable"):
            dumps(obj)
        with pytest.raises(orjson.JSONEncodeError, match="unrepresentable"):
            dumps(obj, orjson.OPT_NAIVE_UTC)


@pytest.mark.parametrize(
    "unit,value,expected",
    [
        ("Y", 8029, "9999-01-01T00:00:00"),
        ("Y", -1970, "0000-01-01T00:00:00"),
        ("M", 96359, "9999-12-01T00:00:00"),
        ("D", 2932896, "9999-12-31T00:00:00"),
        ("D", -719528, "0000-01-01T00:00:00"),
        ("s", 253402300799, "9999-12-31T23:59:59"),
        ("s", -62167219200, "0000-01-01T00:00:00"),
        ("us", 253402300799999999, "9999-12-31T23:59:59.999999"),
        ("ns", I64_MAX, "2262-04-11T23:47:16.854775"),
    ],
)
def test_range_limits(unit, value, expected):
    assert dumps(dt64(unit, value)) == f'["{expected}"]'.encode()
    assert dumps(dt64(unit, value)[0], orjson.OPT_NAIVE_UTC) == f'"{expected}+00:00"'.encode()


@pytest.mark.parametrize(
    "value,expected",
    [
        (-1, "1969-12-01T00:00:00"),
        (-2, "1969-11-01T00:00:00"),
        (-11, "1969-02-01T00:00:00"),
        (-12, "1969-01-01T00:00:00"),
        (-13, "1968-12-01T00:00:00"),
        (-23640, "0000-01-01T00:00:00"),
    ],
)
def test_months_before_1970(value, expected):
    # -1 aborted and -2 raised in 3.6.6; these are the dates numpy gives.
    assert str(dt64("M", value)[0]) == expected[:7]
    assert dumps(dt64("M", value)) == f'["{expected}"]'.encode()


def test_fraction_of_second_before_1970_still_raises():
    # Unchanged from 3.6.6: not a crash, but not supported either.
    with pytest.raises(orjson.JSONEncodeError, match="unrepresentable"):
        dumps(dt64("ms", -500))
    assert dumps(dt64("ms", -1000)) == b'["1969-12-31T23:59:59"]'
