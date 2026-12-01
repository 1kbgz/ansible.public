import contextlib
import importlib.util
import io
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch

SPEC = importlib.util.spec_from_file_location("disk_monitor", Path(__file__).parents[1] / "files/disk-monitor.py")
MONITOR = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MONITOR)


class DiskMonitorTests(unittest.TestCase):
    def setUp(self):
        self.config = {"volume": "/System/Volumes/Data", "threshold_percent": 33}
        self.space = SimpleNamespace(total=100 * 1024**3, used=34 * 1024**3, free=66 * 1024**3)

    def run_check(self, config=None, dry_run=False):
        with patch.object(MONITOR.shutil, "disk_usage", return_value=self.space), contextlib.redirect_stdout(io.StringIO()):
            return MONITOR.check(config or self.config, dry_run)

    def test_threshold_is_configurable(self):
        with patch.object(MONITOR, "notification") as notify:
            self.assertEqual(self.run_check({**self.config, "threshold_percent": 50}), 0)
            notify.assert_not_called()
            self.assertEqual(self.run_check(), 0)
            notify.assert_called_once()
            self.assertIn("34.0%", notify.call_args.args[0])
            self.assertIn("66.0 GiB free", notify.call_args.args[0])

    def test_below_limit_does_not_notify(self):
        self.space.used = 32 * 1024**3
        with patch.object(MONITOR, "notification") as notify:
            self.assertEqual(self.run_check(), 0)
            notify.assert_not_called()

    def test_dry_run_does_not_notify_above_limit(self):
        with patch.object(MONITOR, "notification") as notify:
            self.assertEqual(self.run_check(dry_run=True), 0)
            notify.assert_not_called()

    def test_notification_failure_is_reported(self):
        with patch.object(MONITOR, "notification", side_effect=PermissionError), contextlib.redirect_stderr(io.StringIO()) as error:
            self.assertEqual(self.run_check(), 1)
        self.assertIn("PermissionError", error.getvalue())

    def test_invalid_threshold_rejected(self):
        for threshold in (0, -1, 101):
            with self.subTest(threshold=threshold), self.assertRaises(ValueError):
                MONITOR.usage(self.config["volume"], threshold)


if __name__ == "__main__":
    unittest.main()
