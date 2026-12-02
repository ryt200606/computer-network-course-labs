"""Validate allowed combinations, omitted defaults, ordering and numeric limits."""

from unittest import TestCase

from backend.worker import validate_input


def main():
    test = TestCase()
    for scene, options in (
        ("shaping", {}),
        ("shaping", {"pairs": 2, "low_mbps": 5, "high_mbps": 6}),
        ("shaping", {"high_mbps": 100}),
        ("shaping", {"low_mbps": 19}),
        ("http", {"header_delay_ms": 50}),
        ("http", {"payload_bytes": 64, "header_delay_ms": 2000}),
    ):
        test.assertEqual(validate_input("17", "live", scene, options), scene)
    for scene, options in (
        ("shaping", {"low_mbps": 20}),
        ("shaping", {"high_mbps": 10}),
        ("shaping", {"low_mbps": 4}),
        ("shaping", {"low_mbps": 100, "high_mbps": 100}),
        ("shaping", {"high_mbps": 101}),
        ("shaping", {"low_mbps": 10, "high_mbps": 9}),
        ("shaping", {"low_mbps": True}),
        ("shaping", {"pairs": 11}),
        ("http", {"header_delay_ms": 49}),
        ("http", {"header_delay_ms": 2001}),
        ("http", {"header_delay_ms": False}),
        ("http", {"header_delay_ms": "100"}),
        ("http", {"payload_bytes": 63}),
        ("http", {"endpoint": "example.invalid"}),
    ):
        with test.subTest(scene=scene, options=options):
            test.assertRaises(ValueError, validate_input, "17", "live", scene, options)
    print("scenario inputs passed: 6 valid combinations and 14 invalid boundary cases")


if __name__ == "__main__":
    main()
