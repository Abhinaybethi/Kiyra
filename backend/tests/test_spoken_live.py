import unittest

from realtime.formatting import live_answer, plain_answer
from realtime.prompts import qtype_for_question, realtime_system


class SpokenLiveTests(unittest.TestCase):
    def test_routing(self):
        for question, expected in [
            ("What is a database index?", "conceptual"),
            ("What is a JavaScript function?", "conceptual"),
            ("What is error handling?", "conceptual"),
            ("Compare inner join and left join", "conceptual"),
            ("Write a query to find duplicates", "sql"),
            ("Write a function to reverse a string", "coding"),
            ("How do I fix a broken query?", "debugging"),
            ("Describe a time you fixed a bug", "behavioral"),
        ]:
            with self.subTest(question=question):
                self.assertEqual(qtype_for_question(question), expected)

    def test_spoken_length(self):
        for mode, target in (("short", "2-4 sentences"), ("medium", "70-110 words"),
                             ("detailed", "150-190 words")):
            self.assertIn(target, realtime_system(mode))
        self.assertIn("CODING QUESTION OVERRIDE", realtime_system("short", requires_code=True))

    def test_coverage_before_examples(self):
        prompt = realtime_system()
        self.assertIn("Cover every requested part in order", prompt)
        self.assertIn("Skip code unless requested", prompt)
        self.assertIn("Simple answers can be shorter", prompt)

    def test_code_budget_and_costs(self):
        for options in ({"requires_code": True}, {"qtype": "coding"}):
            prompt = realtime_system(**options)
            self.assertNotIn("Skip code", prompt)
            self.assertNotIn("220-300 words", prompt)
            self.assertIn("time complexity", prompt)
            self.assertIn("auxiliary space complexity", prompt)
            self.assertIn("expected output", prompt)

    def test_definition(self):
        text = plain_answer("**Node.js** runs JavaScript. It uses V8.")
        self.assertEqual(live_answer(text, "What is Node.js?", "conceptual", False),
                         "Definition\nNode.js runs JavaScript.\n\nWorking Mechanism\nIt uses V8.")

    def test_comparison(self):
        text = "They handle different tasks.\n\nExpress provides routing."
        out = live_answer(text, "Node.js vs Express", "conceptual", False)
        self.assertIn("\n\nKey Differences\n", out)
        self.assertEqual(out, live_answer(out, "Node.js vs Express", "conceptual", False))

    def test_no_invented_details(self):
        self.assertEqual(live_answer("I used Python.", "Why?", "behavioral", False),
                         "Answer\nI used Python.")
        self.assertEqual(live_answer("", "", "conceptual", False), "")

    def test_code_preserved(self):
        for text, required in [("```python\n# Keep this\npass\n```", False),
                               ("Use a loop. Iterate once.", True)]:
            self.assertEqual(live_answer(text, "", "conceptual", required), text)


class TopicTests(unittest.TestCase):
    question = "what is a nodejs and expressjs ?"

    def test_two_topics(self):
        prompt = realtime_system(question=self.question)
        self.assertIn("Node.js\nDefinition: ...\nDetails: ...\n\nExpress.js", prompt)
        self.assertIn("No code", prompt)
        answer = "Node.js is a runtime. It uses V8. Express.js is a framework. It routes requests."
        expected = ("Node.js\nDefinition: Node.js is a runtime.\nDetails: It uses V8.\n\n"
                    "Express.js\nDefinition: Express.js is a framework.\nDetails: It routes requests.")
        for source in (answer, expected):
            self.assertEqual(live_answer(source, self.question, "conceptual", False), expected)

    def test_lists_and_guards(self):
        from realtime.formatting import definition_topics
        self.assertEqual(definition_topics("Explain EC2, S3, RDS, Nginx and PM2?"),
                         ["EC2", "S3", "RDS", "Nginx", "PM2"])
        for q in ("What is Node.js and how does it work?", "Compare Node.js and Express.js",
                  "Explain Node.js and Express.js with code", "What is Node.js?"):
            self.assertFalse(definition_topics(q))
        self.assertIn("CODING QUESTION OVERRIDE", realtime_system(question=self.question, requires_code=True))
        partial = "Node.js runs JavaScript."
        self.assertEqual(live_answer(partial, self.question, "conceptual", False), partial)

    def test_misspelled_topics_and_echo(self):
        from realtime.formatting import definition_topics
        for typo in ("throtlling", "throttling", "throtling"):
            q = "what is curring and " + typo
            self.assertEqual(definition_topics(q), ["Currying", "Throttling"])
            self.assertIn("Currying\nDefinition:", realtime_system(question=q))
            answer = ("Currying\nDefinition: Nested unary functions.\nDetails: Try add(2)(3)."
                      "\n\nThrottling\nDefinition: Limit frequency.\nDetails: Run once per interval.")
            self.assertEqual(live_answer("Current question: " + q + "\n\n" + answer,
                                         q, "conceptual", False), answer)
        self.assertEqual(definition_topics("Explain curl and throttling"), ["curl", "Throttling"])
