"""Headless tests for the optional session brief."""
import importlib.util
from pathlib import Path
import unittest
from unittest.mock import Mock

from setup_wizard import SetupWizard

path = Path(__file__).resolve().parents[1] / "backend/realtime/interview_brief.py"
spec = importlib.util.spec_from_file_location("interview_brief", path)
brief = importlib.util.module_from_spec(spec)
spec.loader.exec_module(brief)


class InterviewBriefTests(unittest.TestCase):
    def test_optional_and_bounded(self):
        for value in (None, {}, "   "):
            self.assertEqual(brief.with_brief("Question", value), "Question")
        self.assertEqual(len(brief.clean_brief("x" * 801)), 800)

    def test_example_does_not_replace_notes(self):
        wizard = SetupWizard.__new__(SetupWizard)
        wizard.txt_focus = Mock()
        wizard.status = Mock()
        wizard.txt_focus.get.return_value = "My notes"
        wizard._fill_focus()
        wizard.txt_focus.insert.assert_not_called()
        wizard.txt_focus.get.return_value = ""
        wizard._fill_focus()
        example = wizard.txt_focus.insert.call_args.args[1]
        for question in ("Explain middleware", "Now use Python"):
            prompt = brief.with_brief(question, example)
            self.assertIn("Node.js", prompt)
            self.assertIn("Never invent experience", prompt)
            self.assertTrue(prompt.endswith(question))

    def test_navigation_limit_and_result(self):
        wizard = SetupWizard.__new__(SetupWizard)
        wizard._page = 2
        wizard.status = wizard.txt_focus = Mock()
        wizard._show = Mock()
        wizard.txt_focus.get.return_value = "x" * 801
        wizard._next()
        wizard._show.assert_not_called()
        wizard.txt_focus.get.return_value = "  Full stack  "
        wizard._next()
        wizard._show.assert_called_once_with(3)
        wizard.username = wizard.account = wizard.auth_token = None
        wizard.dev_bypass = False
        wizard.job_description_id = 5
        wizard._close = Mock()
        wizard._finish()
        self.assertEqual(wizard.result["interview_brief"], "Full stack")
        self.assertEqual(wizard.result["job_description_id"], 5)
