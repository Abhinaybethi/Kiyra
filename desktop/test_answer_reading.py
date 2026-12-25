"""Headless replay of overlay callbacks with controlled Text and Canvas objects."""
import unittest
from types import SimpleNamespace
from unittest.mock import Mock

from stealth_overlay import StealthOverlayApp


class ReadingTests(unittest.TestCase):
    def setUp(self):
        app = self.app = StealthOverlayApp.__new__(StealthOverlayApp)
        app.root = Mock()
        app._safe_after = lambda fn: fn()
        app._paint_dot = app._cancel_answer_auto_hide = app._print_ui_perf = Mock()
        app._answer_notice = app._resize_section_text = app._highlight_topics = Mock()
        app._listening_mode = True
        app._answer_widgets = []
        app._answer_reflow_pending = False
        app._wheel_job = None
        app._wheel_remaining = 0
        app._answer_size = 13
        app.ans_canvas = Mock()
        app.ans_canvas.yview.return_value = (0, 1)
        app._stable_answer_txt = txt = Mock()
        self.body = "Previous answer"
        txt.get.side_effect = lambda *args: self.body
        txt.delete.side_effect = self.delete
        txt.insert.side_effect = self.insert
        app._ui_stream_answer("", reset=True)

    def delete(self, start, end):
        self.body = self.body[:int(start[4:-1])] if "+" in start else ""

    def insert(self, index, text):
        self.body += text

    def stream(self, value):
        self.app._ui_stream_answer(value, append=True)
        self.app._flush_answer_reflow()

    def test_nginx_replay(self):
        self.stream("Ngi")
        self.assertEqual(self.body, "Previous answer")
        self.stream("nx is a web ser")
        self.assertEqual(self.body.strip(), "Nginx is a web")
        self.stream("ver. It proxies requests.")
        self.app._ui_update_answer({"answer": "Definition\nNginx is a web server.\n\nWorking Mechanism\nIt proxies requests."})
        self.assertEqual(self.body, "Definition\nNginx is a web server.\n\nWorking Mechanism\nIt proxies requests.")
        self.assertEqual(self.app._stable_answer_txt.delete.call_count, 2)
        self.app.ans_canvas.yview_moveto.assert_called_once_with(0)

    def test_paused_tail_and_stale_callback(self):
        self.app._active_request_id = "one"
        self.stream("I used faster-whisper")
        flush = self.app.root.after.call_args.args[1]
        flush()
        self.assertEqual(self.body, "I used faster-whisper")
        self.stream(" for recognition")
        old = self.app.root.after.call_args.args[1]
        self.app._active_request_id = "two"
        old()
        self.assertNotIn("recognition", self.body)

    def test_keep_real_correction(self):
        self.stream("Express is a runtime. ")
        self.app._ui_update_answer({"answer": "Express is a framework."})
        self.assertEqual(self.body, "Express is a framework.")

    def test_labels_and_code(self):
        body = "Node.js\nDefinition: Runtime\n\nExpress.js\nDefinition: Framework"
        self.assertEqual(self.app._reading_text("◆ Answer\nSay it: " + body), body)
        self.assertEqual(self.app._reading_text("Answer the request."), "Answer the request.")
        code = "```js\n  const answer = 42;\n```"
        self.assertEqual(self.app._reading_text(code), code)

    def test_scroll_does_not_snap(self):
        self.stream("First paragraph. ")
        canvas = self.app.ans_canvas
        canvas.winfo_height.return_value = 400
        canvas.yview.side_effect = [(0, .4), (.02, .42), None]
        self.app._on_answer_wheel(SimpleNamespace(delta=-120))
        self.assertEqual(canvas.yview_scroll.call_args.args, (18, "units"))
        self.app.root.after.assert_called_once()
        self.stream("Second paragraph. ")
        canvas.yview_moveto.assert_called_once_with(0)
        self.app._answer_scrollbar("moveto", .3)
        self.app.root.after_cancel.assert_called_once()

    def test_error_only_status_row(self):
        self.app.lbl_inference = Mock()
        self.app._answer_container = Mock()
        StealthOverlayApp._answer_notice(self.app, "Check model")
        self.app.lbl_inference.pack.assert_called_once()
        StealthOverlayApp._answer_notice(self.app, "")
        self.app.lbl_inference.pack_forget.assert_called_once()


class PendingDraftTests(unittest.TestCase):
    def test_pending_visible_and_send_reenabled(self):
        app = StealthOverlayApp.__new__(StealthOverlayApp)
        app._safe_after = lambda callback: callback()
        app._render_live = app._clamp_history_index = Mock()
        app._question_history = []
        app._transcript_history = []
        app._listening_panel = Mock()
        app.btn_send = Mock()
        app._live_transcript = "First question"
        app._ui_turn_submitted({"question": "First question", "next_turn_id": "t2"})
        app._ui_transcript_segment({"turn_id": "t2", "current": "Next question", "can_send": True})
        self.assertEqual(app._live_transcript, "Next question")
        self.assertEqual(app.btn_send.config.call_args.kwargs["state"], "disabled")
        app._ui_listening_started({"turn_id": "t2", "can_send": True})
        app._assistant_state = "ready"
        app._apply_send_state()
        self.assertEqual(app.btn_send.config.call_args.kwargs["state"], "normal")
        self.assertEqual(app._live_transcript, "Next question")
        self.assertEqual(app._transcript_history, ["First question"])

    def test_send_locked_through_final_segment_and_retry(self):
        app = StealthOverlayApp.__new__(StealthOverlayApp)
        app._listening_mode = app._can_send = True
        app._assistant_state = "ready"
        app._display_turn = "t2"
        app._safe_after = lambda callback: callback()
        app._render_live = app._answer_notice = Mock()
        app.session_tools = Mock()
        app._send_ws_message = Mock(side_effect=[False, True])
        app._live_partial = "new"
        app._ui_transcript_partial({"turn_id": "t1", "text": "old"})
        self.assertEqual(app._live_partial, "new")
        app._send_turn()
        self.assertTrue(app._can_send)
        app._send_turn()
        app._ui_transcript_segment({"turn_id": "t2", "current": "More words", "can_send": True})
        app._send_turn()
        self.assertEqual(app._send_ws_message.call_count, 2)
        self.assertEqual(app._send_ws_message.call_args.args[0],
                         {"type": "turn.send", "payload": {"turn_id": "t2"}})
        app._ui_turn_error({"code": "too_short"})
        self.assertIsNone(app._pending_send)

    def test_enter_clears_immediately_and_displays_only_next_draft(self):
        from stealth_overlay import LIVE_PLACEHOLDER
        app = StealthOverlayApp.__new__(StealthOverlayApp)
        app._safe_after = lambda fn: fn()
        app._listening_mode = app._listening_active = True
        app._assistant_state = "ready"
        app._pending_send = None
        app._display_turn = "t1"
        app._live_transcript = ""
        app._live_partial = "Question one"
        app._can_send = False
        app._transcript_history = []
        app._question_history = []
        app._listening_panel = app.session_tools = Mock()
        app._render_history = app._clamp_history_index = Mock()
        app.text_primary = app.text_secondary = "white"
        app.txt_live = Mock()
        app.entry_manual = Mock()
        app.entry_manual.get.return_value = ""
        app._send_ws_message = Mock(return_value=True)
        event = SimpleNamespace(widget=app.entry_manual)
        app._on_question_enter(event)
        self.assertEqual(app.txt_live.insert.call_args.args[1], LIVE_PLACEHOLDER)
        app._ui_turn_error({"code": "empty_turn"})
        self.assertEqual(app.txt_live.insert.call_args.args[1], "Question one")
        app._on_question_enter(event)
        app._ui_turn_submitted({"question": "Question one", "next_turn_id": "t2"})
        self.assertEqual(app.txt_live.insert.call_args.args[1], LIVE_PLACEHOLDER)
        app._ui_transcript_partial({"turn_id": "t2", "text": "Question two"})
        self.assertEqual(app.txt_live.insert.call_args.args[1], "Question two")
        app._on_question_enter(event)
        self.assertEqual(app._send_ws_message.call_count, 2)

    def test_preview_appends_then_corrects_while_answer_streams(self):
        app = StealthOverlayApp.__new__(StealthOverlayApp)
        app._listening_panel = app._listening_active = True
        app._assistant_state = "generating"
        app._live_transcript = ""
        app._safe_after = lambda fn: fn()
        app._render_history = Mock()
        app.text_secondary = "gray"
        app.txt_live = Mock()
        app.txt_live.get.return_value = "Explain"
        app._ui_transcript_partial({"text": "Explain express"})
        app.txt_live.delete.assert_not_called()
        app.txt_live.insert.assert_called_once_with("end-1c", " express")
        app.txt_live.get.return_value = "Explain express"
        app._ui_transcript_partial({"text": "Explain Express.js"})
        app.txt_live.insert.assert_called_with("1.0", "Explain Express.js")
