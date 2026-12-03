import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "observability"


def load_events():
    lines = (ROOT / "examples" / "stage-events.jsonl").read_text().splitlines()
    return [json.loads(line) for line in lines if line.strip()]


class ObservabilityExampleTest(unittest.TestCase):
    def test_examples_match_schema(self):
        try:
            import jsonschema
        except ImportError:
            self.skipTest("jsonschema not installed")
        schema = json.loads((ROOT / "stage-event.schema.json").read_text())
        validator = jsonschema.Draft202012Validator(schema)
        for event in load_events():
            errors = list(validator.iter_errors(event))
            self.assertEqual(errors, [], event)

    def test_business_ack_refers_to_successful_delivery(self):
        events = load_events()
        delivered = {e["mft.transfer.id"] for e in events
                     if e["mft.stage"] == "delivered" and e["mft.status"] == "success"}
        acks = [e for e in events if e["mft.stage"] == "business_ack"]
        self.assertTrue(acks)
        for ack in acks:
            self.assertIn(ack["mft.ack.ref"], delivered)

    def test_failed_events_have_error_class(self):
        for event in load_events():
            if event["mft.status"] == "failed":
                self.assertIn("mft.error.class", event)


if __name__ == "__main__":
    unittest.main()
