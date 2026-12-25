import unittest

from backend.app.engines.privacy_engine import (
    scan_text,
    sanitize_text
)


class PrivacyGuardTests(unittest.TestCase):

    def test_email(self):

        result = scan_text(
            "Email: student@example.invalid"
        )

        self.assertIn(
            "EMAIL",
            result["categories"]
        )

        self.assertNotIn(
            "student@example.invalid",
            result["redacted_text"]
        )

    def test_aadhaar_pattern(self):

        result = scan_text(
            "Aadhaar: 2345 6789 0123"
        )

        self.assertIn(
            "AADHAAR",
            result["categories"]
        )

    def test_pan_pattern(self):

        result = scan_text(
            "PAN: ABCDE1234F"
        )

        self.assertIn(
            "PAN",
            result["categories"]
        )

    def test_phone_pattern(self):

        result = scan_text(
            "Phone: +91 9876543210"
        )

        self.assertIn(
            "PHONE",
            result["categories"]
        )

    def test_payment_card(self):

        result = scan_text(
            "Card: 4111 1111 1111 1111"
        )

        self.assertIn(
            "CARD",
            result["categories"]
        )

    def test_api_key(self):

        result = scan_text(
            "api_key=DEMO_TEST_SECRET"
        )

        self.assertIn(
            "CREDENTIAL",
            result["categories"]
        )

        self.assertNotIn(
            "DEMO_TEST_SECRET",
            result["redacted_text"]
        )

    def test_password(self):

        result = sanitize_text(
            'password="Example test password"'
        )

        self.assertNotIn(
            "Example test password",
            result
        )

    def test_bearer_token(self):

        result = scan_text(
            "Authorization: Bearer demo-test-token"
        )

        self.assertIn(
            "TOKEN",
            result["categories"]
        )

    def test_safe_text(self):

        text = "Explain machine learning."

        result = scan_text(text)

        self.assertEqual(
            result["total_detections"],
            0
        )

        self.assertEqual(
            result["redacted_text"],
            text
        )

    def test_multiple_detections(self):

        result = scan_text(
            "Contact student@example.invalid. "
            "PAN: ABCDE1234F. "
            "api_key=DEMO_SECRET"
        )

        self.assertEqual(
            result["total_detections"],
            3
        )

        self.assertEqual(
            result["risk_level"],
            "critical"
        )

    def test_overlapping_patterns(self):

        result = scan_text(
            "password=student@example.invalid"
        )

        self.assertEqual(
            result["total_detections"],
            1
        )

        self.assertNotIn(
            "student@example.invalid",
            result["redacted_text"]
        )


if __name__ == "__main__":

    unittest.main(verbosity=2)