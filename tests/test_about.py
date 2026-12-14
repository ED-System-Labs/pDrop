"""Verify the About update link is opened only after confirmation."""
import unittest
from unittest.mock import Mock, patch

from pDrop import App, RELEASES_URL


class AboutTests(unittest.TestCase):
    def test_updates_confirmation(self):
        parent = Mock()
        with patch("pDrop.messagebox.askyesno", return_value=False) as confirm, patch("pDrop.webbrowser.open") as browser:
            App._confirm_updates(Mock(), parent)
            confirm.assert_called_once_with("Check for updates?", "Open the pDrop releases page in your web browser?", parent=parent)
            browser.assert_not_called()
        with patch("pDrop.messagebox.askyesno", return_value=True), patch("pDrop.webbrowser.open") as browser:
            App._confirm_updates(Mock(), parent)
            browser.assert_called_once_with(RELEASES_URL)
