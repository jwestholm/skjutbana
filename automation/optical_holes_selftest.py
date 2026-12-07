"""Small tests for measured-stamp profiles used by the optical projector lab."""
from __future__ import annotations

import unittest

from automation.bench.optical_holes import _projected_stamp_profile


class ProjectedStampProfileTests(unittest.TestCase):
    def test_co2_proxy_scales_airgun_stamp_and_lowers_gain(self):
        profile = _projected_stamp_profile("stamps_airgun_co2proxy")
        self.assertEqual(profile["kind"], "real_stamp")
        self.assertEqual(profile["scale"], (0.55, 0.65))
        self.assertEqual(profile["gain"], (2.5, 4.0))

    def test_existing_measured_profiles_are_unchanged(self):
        ar15 = _projected_stamp_profile("stamps_ar15")
        airgun = _projected_stamp_profile("stamps_airgun")
        self.assertEqual(ar15["kind"], "real_stamp_ar15")
        self.assertEqual(ar15["scale"], (0.95, 1.0))
        self.assertEqual(airgun["kind"], "real_stamp")
        self.assertEqual(airgun["scale"], (0.95, 1.0))

    def test_unknown_profile_fails_closed(self):
        with self.assertRaises(ValueError):
            _projected_stamp_profile("unrecognized")


if __name__ == "__main__":
    unittest.main(verbosity=2)
