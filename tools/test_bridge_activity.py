import io
import unittest
from contextlib import redirect_stdout

from bridge_activity import change, connections, report


class BridgeActivityTests(unittest.TestCase):
    sample = """0 0 [::ffff:192.0.2.1]:12345 [::ffff:192.0.2.2]:5050 sk:a
    cubic bytes_received:20 lastrcv:250
0 0 [::ffff:192.0.2.1]:12345 [::ffff:192.0.2.2]:5051 sk:b
    cubic bytes_received:30 lastrcv:60000
0 0 192.0.2.2:5051 192.0.2.1:12345 sk:c
    cubic bytes_received:20 lastrcv:0"""

    def test_separate_connections_and_hide_addresses(self):
        before = dict(connections(self.sample, [12345]))
        after = dict(connections(self.sample.replace("received:20", "received:27"), [12345]))
        output = io.StringIO()
        with redirect_stdout(output):
            report(before, after, [12345, 12346], False)
        self.assertEqual(len(before), 2)
        self.assertNotIn("192.0.2", output.getvalue())
        self.assertIn("12345 peer-1 7 0.2s", output.getvalue())
        self.assertIn("12345 peer-1 0 60.0s", output.getvalue())
        self.assertIn("12346 no established", output.getvalue())

    def test_reused_ports_and_missing_counters(self):
        before = dict(connections(self.sample, [12345]))
        after = dict(connections(self.sample.replace("sk:a", "sk:d"), [12345]))
        self.assertEqual(change(before, after, next(iter(before))), "closed")
        self.assertEqual(change(before, after, next(iter(after))), "new")
        self.assertEqual(change({1: {}}, {1: {}}, 1), "unknown")
