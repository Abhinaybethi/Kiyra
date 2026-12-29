"""Live Tk layout exercise. No capture, server or microphone required."""
import tkinter as tk
import unittest
from unittest.mock import patch

from stealth_overlay import StealthOverlayApp


class LayoutTests(unittest.TestCase):
    def test_switch_while_streaming(self):
        try:
            root = tk.Tk()
        except tk.TclError as exc:
            self.skipTest(str(exc))
        self.addCleanup(root.destroy)
        with patch.object(StealthOverlayApp, "_realize_window", lambda app: root.deiconify()), \
                patch.object(StealthOverlayApp, "_populate_devices"), \
                patch.object(StealthOverlayApp, "_bind_shortcuts"):
            a = StealthOverlayApp(root)
        a._safe_after = lambda callback: callback()
        a._build_listening_panel()
        a._assistant_state = "listening"
        a._can_send = True
        a._apply_send_state()
        a.entry_manual.delete(0, "end")
        a.entry_manual.insert(0, "saved draft")
        a._render_answer({"answer": "First phrase"})
        root.update()
        old = root.geometry(), root.minsize()
        layout = a.top_layout
        widget = a._stable_answer_txt
        original_order = a._overlay.pack_slaves()
        for folded in [False, True]:
            layout.toggle.invoke()
            root.update()
            self.assertEqual(root.winfo_width(), 480)
            self.assertLessEqual(abs(root.winfo_x()*2 + 480 - root.winfo_screenwidth()), 2)
            self.assertTrue(layout.restore.winfo_ismapped())
            self.assertTrue(layout.send.winfo_ismapped())
            self.assertTrue(a.txt_live.winfo_ismapped())
            self.assertFalse(a._features_panel.winfo_ismapped())
            a._ui_stream_answer("", reset=True)
            a._ui_stream_answer("Streaming ", append=True)
            height = root.winfo_height()
            layout.fold.invoke()
            root.update()
            self.assertLess(root.winfo_height(), height)
            if not folded:
                layout.fold.invoke()
            layout.restore.invoke()
            root.update()
            a._ui_stream_answer("answer ", append=True)
            self.assertIs(a._stable_answer_txt, widget)
            self.assertIn("Streaming answer", widget.get("1.0", "end"))
            self.assertEqual(a.entry_manual.get(), "saved draft")
            self.assertEqual((root.geometry(), root.minsize()), old)
            self.assertEqual(a._overlay.pack_slaves(), original_order)
            self.assertTrue(a.btn_close.winfo_ismapped())
