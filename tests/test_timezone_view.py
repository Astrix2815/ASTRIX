import unittest
from zoneinfo import ZoneInfo

from museum.timezone_view import TIMEZONE_CHOICES


class TimezonePickerTests(unittest.TestCase):
    def test_picker_contains_24_unique_valid_iana_zones(self):
        self.assertEqual(len(TIMEZONE_CHOICES), 24)
        self.assertEqual(len(set(TIMEZONE_CHOICES)), 24)
        for zone_name in TIMEZONE_CHOICES:
            with self.subTest(zone=zone_name):
                ZoneInfo(zone_name)
        for region_zone in ("Africa/Nairobi", "Asia/Ho_Chi_Minh", "Australia/Sydney", "Pacific/Auckland"):
            self.assertIn(region_zone, TIMEZONE_CHOICES)


if __name__ == "__main__":
    unittest.main()
