import unittest
from unittest.mock import patch
import config
from booth.printing import print_file


class PrintingTests(unittest.TestCase):
    def test_custom_strip_without_scaling(self):
        with patch("booth.printing.subprocess.run") as run:
            run.return_value.stdout = "job 1"
            self.assertEqual(print_file("strip.png"), "job 1")
            args = run.call_args.args[0]
            self.assertIn(f"media=Custom.{config.WIDTH_IN:g}x{config.HEIGHT_IN:g}in", args)
            self.assertIn("print-scaling=none", args)
            self.assertEqual(args[-1], "strip.png")
