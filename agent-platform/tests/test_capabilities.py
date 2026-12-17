import unittest

from agent_platform.model.capabilities import (
    CapabilityProfile, FailureClass, classify_failure, feature_decision,
    sanitize_probe_error,
)


class CapabilityProfileTests(unittest.TestCase):
    def test_unknown_features_fail_closed(self):
        profile = CapabilityProfile("local", "model-x", "openai-compatible")
        decision = feature_decision(profile, "tool_calling")
        self.assertFalse(decision.enabled)
        self.assertIn("fallback", decision.reason)

    def test_parallel_calls_require_tool_calling(self):
        with self.assertRaises(ValueError):
            CapabilityProfile(
                "gateway", "model-y", "chat-completions",
                parallel_tool_calls=True,
            )

    def test_fingerprint_is_deterministic_and_sensitive(self):
        a = CapabilityProfile("local", "model-x", "chat", streaming=True)
        b = CapabilityProfile("local", "model-x", "chat", streaming=True)
        c = CapabilityProfile("local", "model-x", "chat", streaming=False)
        self.assertEqual(a.fingerprint(), b.fingerprint())
        self.assertNotEqual(a.fingerprint(), c.fingerprint())

    def test_failure_categories_are_stable(self):
        self.assertEqual(classify_failure("schema"), FailureClass.TOOL_SCHEMA)
        self.assertEqual(classify_failure("execution"), FailureClass.EXECUTION)
        with self.assertRaises(ValueError):
            classify_failure("guess")

    def test_probe_error_does_not_leak_exception_message(self):
        message = sanitize_probe_error(RuntimeError("Authorization: Bearer secret-token"))
        self.assertNotIn("secret-token", message)
        self.assertIn("redacted", message)


if __name__ == "__main__":
    unittest.main()
