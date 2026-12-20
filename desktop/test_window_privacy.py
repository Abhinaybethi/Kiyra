"""Platform-independent tests of the per-window Windows API contract."""
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch
if __package__:
    from . import window_privacy as privacy
else:
    import window_privacy as privacy


class WindowPrivacyTests(unittest.TestCase):
    def test_verify_wrapper_and_readback(self):
        api = Mock()
        api.GetAncestor.return_value = 999
        def read(handle, value):
            value._obj.value = 17
            return True
        api.GetWindowDisplayAffinity.side_effect = read
        self.assertTrue(privacy._exclude(23, api))
        api.GetAncestor.assert_called_once_with(23, 2)
        api.SetWindowDisplayAffinity.assert_called_once_with(999, 17)

    def test_reject_unverified_value(self):
        self.assertFalse(privacy._exclude(23, Mock()))

    def test_no_child_fallback(self):
        api = Mock()
        api.GetAncestor.return_value = 0
        self.assertFalse(privacy._exclude(23, api))
        api.SetWindowDisplayAffinity.assert_not_called()

    def test_cancel_on_rejected_map_ignore_children(self):
        window, cancel = Mock(), Mock()
        with patch.object(privacy, 'sys') as system, patch.object(
                privacy.ctypes, 'WinDLL', create=True) as dll:
            system.platform = 'win32'
            system.getwindowsversion.return_value.build = 19045
            dll.return_value.SetWindowDisplayAffinity.return_value = False
            privacy.protect_window(window, 'selector', cancel)
            callback = window.bind.call_args.args[1]
            callback(SimpleNamespace(widget=Mock()))
            cancel.assert_not_called()
            callback(SimpleNamespace(widget=window))
            cancel.assert_called_once()

