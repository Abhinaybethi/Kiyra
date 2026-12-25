"""Small topic-specific reference notes for live developer questions."""
import re


def spoken_terms(text):
    # Avoid changing ordinary phrases like "a user has one account".
    for pattern, name in (
        (r"mongo\s+d\s*b", "MongoDB"), (r"node\s+(?:dot\s+)?j\s*s", "Node.js"),
        (r"express\s+(?:dot\s+)?j\s*s", "Express.js"),
        (r"m[eau]rn\s+stack", "MERN stack"), (r"sequel\s+ize", "Sequelize"),
        (r"j\s+w\s+t", "JWT"),
    ):
        text = re.sub(r"\b" + pattern + r"\b", name, text, flags=re.I)
    method = r"(?:has\s*one|has\s*many|belongs(?:\s*to)?)"
    if re.search(rf"\b{method}(?:\(\))?\s+(?:and|vs\.?|versus|or)\s+{method}\b", text, re.I) or re.search(
            rf"\b(?:explain|define|what is|what's)\s+{method}(?=\s+(?:in Sequelize|method|association)|[?.!]*$)", text, re.I):
        for pattern, name in ((r"has\s*one", "hasOne"), (r"has\s*many", "hasMany"),
                              (r"belongs(?:\s*to)?", "belongsTo")):
            text = re.sub(r"\b" + pattern + r"\b", name, text, flags=re.I)
    return text


_NOTES = (
    (r"\b(hasone|belongsto|hasmany|sequelize)\b|\bbelongs\(",
     "Sequelize is a SQL ORM. The method is belongsTo(), not belongs(). "
     "User.hasOne(Profile, { foreignKey: 'userId' }) puts the key on the target Profile. "
     "Profile.belongsTo(User, { foreignKey: 'userId' }) uses that same key on the source Profile. "
     "Profile.userId references User.id. Enforce one-to-one with a UNIQUE constraint on Profile.userId. "
     "User.hasMany(Expense) allows multiple expenses per user. Only cover the requested relationship."),
    (r"\b(jwt|authentication|authorization)\b",
     "Authentication verifies identity. Authorization checks permission. Verify the JWT and scope "
     "expense queries to the authenticated user. A valid token alone does not grant ownership."),
    (r"\b(mongoose|populate|objectid)\b",
     "In Mongoose, embed related data or use an ObjectId reference with ref. "
     "Expense.findById(id).populate('user') loads the referenced user. Sequelize methods do not apply."),
    (r"\b(mongodb|compound index|indexing)\b",
     "MongoDB stores BSON documents. For per-user expenses sorted newest first, "
     "a compound index { userId: 1, createdAt: -1 } can support both filtering and ordering."),
    (r"\b(middleware|express(?:\.js)?)\b",
     "Express middleware receives req, res and next. An auth check can return 401 or call next() "
     "to continue to the expense route. Sending a response ends this example's request."),
    (r"\b(useeffect|react hooks?)\b",
     "React useEffect synchronizes a component with external systems after commit. "
     "A chat subscription effect disconnects on cleanup before reconnecting for a changed roomId or on unmount."),
    (r"\b(usestate|react state)\b",
     "React state is a snapshot for a render. setCount(c => c + 1) queues an update based on pending state."),
    (r"\b(event\s*loop|async\s*(?:/|and)?\s*await)\b",
     "In Node.js, await suspends the current async function. While a database query is pending, "
     "other request handlers can run. CPU-heavy synchronous JavaScript still blocks the event loop."),
    (r"\b(mern|full[ -]?stack)\b",
     "MERN means MongoDB, Express, React and Node.js. Trace a React form through an Express route "
     "running on Node.js to a MongoDB write and a JSON response."),
)


def developer_prompt(system, question, qtype, requires_code):
    if qtype != "conceptual" and not requires_code:
        return system
    question = spoken_terms(question)
    notes = [note for pattern, note in _NOTES if re.search(pattern, question, re.I)]
    if not requires_code:
        system += ("\nLead with the direct answer in one sentence. Put each following sentence on its own line. "
                   "For a simple concept, give one mechanism and one concrete example, then stop. "
                   "Prefer MERN examples when relevant. Respect explicitly named technologies and requested depth.")
    if notes:
        system += "\nRelevant reference facts for examples only, never personal history:\n" + "\n".join(notes[:2])
    return system
