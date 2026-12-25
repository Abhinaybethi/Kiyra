from realtime.mern import developer_prompt, spoken_terms
from realtime.formatting import live_answer


def test_technical_speech():
    assert spoken_terms("Explain has one and belongs to") == "Explain hasOne and belongsTo"
    assert spoken_terms("Node J S and Mongo D B") == "Node.js and MongoDB"
    assert spoken_terms("A user has one account") == "A user has one account"


def test_relationship_example():
    prompt = developer_prompt("", "hasOne() and belongs()", "conceptual", False)
    assert "Profile.belongsTo(User" in prompt and "User.hasOne(Profile" in prompt
    assert "UNIQUE" in prompt
    assert "Profile.belongsTo" not in developer_prompt("", "Mongoose populate", "conceptual", False)


def test_technical_layout():
    answer = live_answer("Node.js runs JavaScript. It uses V8. Express runs on it.",
                         "What is Node.js?", "conceptual", False)
    assert answer == "Definition\nNode.js runs JavaScript.\n\nWorking Mechanism\nIt uses V8.\nExpress runs on it."
    code = "Read this. Keep it.\n```js\nconsole.log(1)\n```"
    assert live_answer(code, "", "coding", True) == code


def test_one_to_many_uses_repeated_keys():
    prompt = developer_prompt("", "hasMany and belongsTo", "conceptual", False)
    assert "Expense.belongsTo" in prompt and "User.hasOne" not in prompt


def test_followup_and_comparison():
    follow = developer_prompt("", "Give an example of useEffect", "conceptual", False,
                              original="Give me an example", followup=True)
    assert "Start with the example" in follow and "roomId" in follow
    comparison = developer_prompt("", "useMemo vs useCallback", "conceptual", False)
    assert "deciding difference" in comparison and "function reference" in comparison
    assert "roomId" not in comparison


def test_definition_stays_one_sentence():
    result = live_answer("State holds component data. It can change.\n\nExample here.",
                         "What is state?", "conceptual", False)
    assert "State holds component data.\n\nWorking Mechanism\nIt can change." in result
