import unittest

from museum.config import DIG_REST_HOURS


class DigRecoveryDurationTests(unittest.TestCase):
    def test_post_claim_dig_recovery_is_one_hour(self):
        self.assertEqual(DIG_REST_HOURS, 1)


if __name__ == "__main__":
    unittest.main()
