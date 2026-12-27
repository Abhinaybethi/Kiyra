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


_PROFILE_LINK = r"\b(hasone|belongsto)\b|\bbelongs\("

_NOTES = (
    (r"\b(?:error[ -]handling middleware|error middleware|error handler)\b",
     "Express recognizes an error handler by all four parameters in this order: "
     "(err, req, res, next). Register it after routes. next(err) forwards errors."),
    (r"\b(?:inner join|left join)\b",
     "INNER JOIN keeps matching pairs. LEFT JOIN also keeps unmatched left rows with NULLs "
     "on the right. Example: customers without orders appear only in the left join."),
    (r"\broute parameters?\b",
     "In GET /users/7?active=true with route /users/:id, req.params.id is '7' and req.query.active is 'true'."),

    (_PROFILE_LINK,
     "Sequelize uses belongsTo(). The difference is where the foreign key lives. "
     "User.hasOne(Profile, { foreignKey: 'userId' }) puts it on the target Profile. "
     "Profile.belongsTo(User, { foreignKey: 'userId' }) uses the same key on the source Profile. "
     "For User.id 7, Profile.userId is 7. UNIQUE on Profile.userId prevents a second profile. "
     "belongsTo alone does not imply one-to-one."),
    (r"\bhasmany\b",
     "User.hasMany(Expense, { foreignKey: 'userId' }) and Expense.belongsTo(User, "
     "{ foreignKey: 'userId' }) describe the same one-to-many relationship. "
     "Two expenses can both have userId 7. Unlike a one-to-one link, this key can repeat."),
    (r"\b(belongstomany|many[ -]to[ -]many)\b",
     "Sequelize belongsToMany uses a junction table. Student and Course each use "
     "belongsToMany with through: 'Enrollment'. One enrollment links one student to one course."),
    (r"\b(nginx|engine x)\b",
     "Nginx accepts HTTP requests and can serve static files or reverse proxy /api to Node.js. "
     "For example, GET /api/expenses goes through Nginx to Express, then the response returns through Nginx."),
    (r"\bpm\s*2\b",
     "PM2 supervises Node.js processes and can restart a crashed server. It does not proxy HTTP requests."),
    (r"\b(socket\.?io|websockets?)\b",
     "WebSocket keeps a two-way connection open. Socket.IO adds events, rooms and reconnection. "
     "For chat, check membership before joining a room, persist the message, then broadcast to that room."),
    (r"\b(transactions?|atomicity|acid)\b",
     "A transaction commits related database writes together or rolls them back. "
     "If inserting an expense succeeds but updating the total fails, roll back both writes."),
    (r"\b(promises?|async\s*/?\s*await)\b",
     "A Promise represents a pending, fulfilled or rejected result. An async function returns a Promise. "
     "await resumes on fulfillment or throws on rejection. Use Promise.all for independent requests."),
    (r"\b(props|react state)\b",
     "Props are read-only inputs from a parent. State belongs to a component and changes through a setter. "
     "An expense row can receive amount as a prop and keep isEditing in local state."),
    (r"\b(usememo|usecallback)\b",
     "useMemo caches a calculated value, such as a filtered expense list. useCallback caches a function "
     "reference, such as a handler passed to a memoized child. Dependencies determine reuse."),
    (r"\b(closures?)\b",
     "A closure lets a function access bindings from its lexical scope after the outer function returns. "
     "A counter factory returns an increment function that remembers its own count between calls."),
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


def developer_prompt(system, question, qtype, requires_code, *, original="", followup=False):
    if qtype != "conceptual" and not requires_code:
        return system
    question = spoken_terms(question)
    many_only = re.search(r"\bhasmany\b", question, re.I) and not re.search(
        r"\bhasone\b", question, re.I)
    matches = [(m.start(), note) for pattern, note in _NOTES
               if not (many_only and pattern == _PROFILE_LINK)
               and (m := re.search(pattern, question, re.I))]
    notes = [note for _, note in sorted(matches)]
    request = original or question
    if not requires_code:
        system += ("\nLead with the direct answer in one sentence. Put each following sentence on its own line. "
                   "For a definition, add two useful details and a concrete example with its result. "
                   "Respect explicitly named technologies and requested depth.")
        if followup and re.search(r"\b(example|scenario|illustrate|show me)\b", request, re.I):
            system += ("\nStart with the example itself. Reuse the previous entities. "
                       "Show a specific input, action and result without repeating the definition.")
        elif re.search(r"\b(vs|versus|compare|differences?|differentiate)\b", request, re.I):
            system += ("\nOpen with the deciding difference. Compare both sides using the same "
                       "example and explain when to choose each. Omit the recap.")
        elif re.search(r"^\s*(why|what happens if)\b", request, re.I):
            system += "\nStart with the cause or consequence, then explain the mechanism."
    # Mixed-stack comparisons need both sides, not a single-stack example.
    if re.search(r"\b(django|flask|fastapi|starlette|python|asyncio|spring|java|"
                 r"redux|laravel|rails|asp\.net|go|rust|kafka|nestjs|koa|fastify)\b",
                 question, re.I):
        notes = []
    if notes:
        system += "\nRelevant reference facts for examples only, never personal history:\n" + "\n".join(notes[:2])
    return system
