"""Tests of the update logic that do not need internet or a display:  python -m unittest discover tests"""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))

import updater  # noqa: E402
from scripts import changelog_section  # noqa: E402


class VersionTests(unittest.TestCase):
    def test_parse(self):
        self.assertEqual(updater.Parse_Version('v1.2.3'), (1, 2, 3))
        self.assertEqual(updater.Parse_Version('2.0'), (2, 0, 0))
        self.assertEqual(updater.Parse_Version('garbage'), (0, 0, 0))

    def test_newer(self):
        self.assertTrue(updater.Is_Newer('v1.10.0', '1.9.9'))
        self.assertFalse(updater.Is_Newer('v1.0.0', '1.0.0'))
        self.assertFalse(updater.Is_Newer('0.9.0', '1.0.0'))

    def test_asset_name(self):
        self.assertIn(updater.Asset_Name(), (updater.ASSET_WINDOWS, updater.ASSET_LINUX,
                                             updater.ASSET_MAC_ARM, updater.ASSET_MAC_INTEL, None))


class ChangelogTests(unittest.TestCase):
    def test_downloads_have_updater_names(self):
        table = changelog_section.Downloads('1.0.0')
        for name in (updater.ASSET_WINDOWS, updater.ASSET_LINUX, updater.ASSET_MAC_ARM, updater.ASSET_MAC_INTEL):
            self.assertIn(name, table)


if __name__ == '__main__':
    unittest.main()
