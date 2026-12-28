"""Run from backend with python -m practice.speaking. No microphone or model required."""
from time import monotonic

from realtime.backend_basics import backend_answer
from realtime.speaking import plan

DRILLS = [
    ("What is the difference between req.params, req.query and req.body?",
     "Use one PATCH request. Identify the path value, query option and JSON payload."),
    ("What is asynchronous programming in JavaScript? Explain Promises and async/await.",
     "Explain what pauses, what continues and what happens on rejection."),
    ("What is the difference between hasOne and belongsTo in Sequelize?",
     "Name the table containing the foreign key and the uniqueness constraint."),
    ("What is error-handling middleware in Express.js?",
     "Name the four parameters in order, registration order and next(err)."),
    ("What are primary keys, foreign keys and SQL JOINs? Explain their purpose.",
     "Explain what happens to a user with no orders in both joins."),
]


def main():
    for question, check in DRILLS:
        target = plan(question)
        print(f"\n{question}\nTarget {target.seconds}s. {target.structure}")
        if input("Enter to start, q to exit > ").strip().lower() == "q":
            return
        start = monotonic()
        input("Answer aloud. Press Enter when finished > ")
        elapsed = monotonic() - start
        print(f"{elapsed:.1f}s elapsed. " + ("Try a shorter version." if elapsed > target.seconds else "Within target."))
        print("Self-check:", check, "\nReference answer:\n" + backend_answer(question))


if __name__ == "__main__":
    main()
