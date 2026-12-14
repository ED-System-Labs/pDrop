"""Check Windows accent channel order without requiring a Windows desktop."""
import sys
import unittest
from unittest.mock import Mock, patch

from pDrop import _system_accent


class AccentTests(unittest.TestCase):
    def test_dwm_argb_preserves_rgb_order(self):
        registry = Mock()
        registry.QueryValueEx.return_value = (0xFF7557D9, 4)
        with patch.dict(sys.modules, {"winreg": registry}), patch.object(sys, "platform", "win32"):
            self.assertEqual(_system_accent(), "#7557d9")
            registry.QueryValueEx.return_value = (0xCC123456, 4)
            self.assertEqual(_system_accent(), "#123456")

    def test_registry_error_falls_back_to_blue(self):
        registry = Mock()
        registry.OpenKey.side_effect = OSError("Unavailable")
        with patch.dict(sys.modules, {"winreg": registry}), patch.object(sys, "platform", "win32"):
            self.assertEqual(_system_accent(), "#2867e8")
