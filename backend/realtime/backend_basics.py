"""Short spoken answers for unambiguous backend fundamentals."""
import re


def repair(text):
    if re.search(r"[`{};]|https?://", text):
        return text
    # Repair only complete spoken lists. "Page" and "React Query" are valid on their own.
    text = re.sub(
        r"\b(?:get|ged)\W+post\W+(?:put|pud)\W+(?:patch|page|pach)\W+(?:and\W+)?delete\b",
        "GET, POST, PUT, PATCH and DELETE", text, flags=re.I)
    prefix = r"(?:req|rec|react|request)\W+"
    text = re.sub(
        rf"\b{prefix}(?:params|parameters|perans|forams)\W+{prefix}query\W+(?:and\W+)?{prefix}body\b",
        "req.params, req.query and req.body", text, flags=re.I)
    if re.search(r"\b(?:req|rec)\W+(?:params|perans|parameters)\b", text, re.I):
        text = re.sub(r"\b(?:req|rec)\W+(?:params|perans|parameters)\b", "req.params", text, flags=re.I)
        text = re.sub(r"\b(?:req|rec)\W+query\b", "req.query", text, flags=re.I)
        text = re.sub(r"\b(?:req|rec|react)\W+body\b", "req.body", text, flags=re.I)
    if re.search(r"associations?|hasOne|belongsTo", text, re.I):
        text = re.sub(r"\b(?:and |in )?sequilies\b", "in Sequelize", text, flags=re.I)
    if re.search(r"\bhas\s*one\b", text, re.I) and re.search(r"\bbelongs\s*to\b", text, re.I):
        text = re.sub(r"\bhas\s*one\b", "hasOne", text, flags=re.I)
        text = re.sub(r"\bbelongs\s*to\b", "belongsTo", text, flags=re.I)
        text = re.sub(r"\bin\s*sqlize\b", "in Sequelize", text, flags=re.I)
    if re.search(r"foreign keys?", text, re.I):
        text = re.sub(r"\bEnSQLJoyns\b", "and SQL JOINs", text, flags=re.I)
    for pattern, replacement in (
        (r"\bexpress\?js\b", "Express.js"), (r"\bnginex\b", "Nginx"), (r"\bpackage[?,.]\s*json\b", "package.json"),
        (r"\bexplainpromises\b", "Explain Promises"), (r"\basync,\s*await\b", "async/await"),
        (r"\bobjectrelationalmapper\b", "Object Relational Mapper"), (r"\bbackcend\b", "backend"),
    ):
        text = re.sub(pattern, replacement, text, flags=re.I)
    return text


_DIFF = r"(?:what is the difference between|compare|differentiate between) "
_ANSWERS = (
    (r"(?:what is|define|explain) sequelize(?: in node js)?",
     "Sequelize is an object-relational mapper for Node.js. It maps JavaScript models to tables in relational databases such as MySQL and PostgreSQL.\n"
     "You can define relationships, query records and group writes in transactions.\n"
     "For example, await User.findByPk(42) looks up a user by primary key and returns the user or null."),
    (r"what is node js(?: and)? why (?:is it used|use it) for back ?end development",
     "Node.js is a runtime built on V8 that runs JavaScript outside the browser.\n"
     "Its event loop lets a server handle other requests while it waits for I/O.\n"
     "For example, while one request waits for MySQL, another can fetch a cached response. Long CPU-heavy JavaScript can still block the event loop."),
    (_DIFF + r"dependencies and dev ?dependencies(?: in package json)?",
     "dependencies are packages the application needs at runtime. devDependencies support development, builds or testing.\n"
     "For example, Express serves requests in production, while Jest runs tests during development or CI.\n"
     "After building the app, npm ci --omit=dev can install just the runtime dependencies from the lockfile."),
    (r"(?:what is routing in express(?: js)?(?: and how does it work)?|how does routing work in express(?: js)?)",
     "Express routing matches an HTTP method and a URL path to a handler.\n"
     "For example, app.get('/users/:id', getUser) handles GET /users/42. Express calls getUser with req.params.id set to '42'.\n"
     "A POST to the same path needs its own matching route."),
    (r"how does middleware execution work in express(?: js)?(?: and)? how can you use (?:it|middleware) for authentication and request validation",
     "Express runs matching middleware in registration order. Each function can respond immediately or call next() to pass control along.\n"
     "For example, on POST /expenses, authentication checks the token and returns 401 if it is invalid.\n"
     "express.json() parses the body. A separate validator checks that amount is a positive number and returns 400 if it fails. Only valid requests reach the controller."),
    (_DIFF + r"put (?:and|vs) patch(?: in (?:http|rest(?: apis?)?))?",
     "PUT replaces the full representation of a resource. PATCH describes a partial change.\n"
     "For example, if an expense has an amount and a category, PUT /expenses/42 sends both fields. PATCH can send just the new amount and keep the category.\n"
     "PUT is idempotent. PATCH can be idempotent when setting a value, but incrementing it twice changes the result twice."),
    (_DIFF + r"(?:route|path) parameters and query parameters(?: in express(?: js)?)?",
     "Route parameters identify values in the URL path. Query parameters provide options after the question mark.\n"
     "For example, GET /users/42/expenses?page=2 matches /users/:id/expenses.\n"
     "req.params.id is '42' and req.query.page is '2'. The first identifies the user and the second selects a page."),
    (r"what are the (?:three|3) states of a promise(?: and)? how does async (?:and )?await work with promises",
     "A Promise starts pending and settles as fulfilled with a value or rejected with a reason.\n"
     "An async function returns a Promise. await suspends only that function while other work can continue.\n"
     "For example, await User.findByPk(42) returns the lookup result on success. If the query rejects, await throws and a surrounding try/catch can handle the error."),
    (r"what is an orm(?:(?: and)? how does it help developers interact with relational databases)?",
     "An object-relational mapper, or ORM, connects application objects to relational database tables. A model represents a table and an instance represents a row.\n"
     "For example, Sequelize translates User.findByPk(42) into a SQL query. It also helps define relationships and manage transactions, while still allowing raw SQL."),
    (_DIFF + r"inner join and left (?:outer )?join(?:(?: in| and) sql)?",
     "INNER JOIN returns only matching rows. LEFT JOIN also keeps every row from the left table, filling unmatched columns on the right with NULL.\n"
     "For example, suppose Ana has two orders and Ravi has none. Joining users to orders by user ID gives two rows with INNER JOIN and three with LEFT JOIN, including Ravi."),

    (r"what is node js and how is it different from javascript",
     "JavaScript is a programming language. Node.js is a runtime built on V8 that executes JavaScript outside the browser.\n"
     "For example, the browser provides the DOM to update a page. Node.js provides HTTP and file APIs to serve requests and read files."),
    (r"what is npm and what is the purpose of package json",
     "npm is a package manager for JavaScript. It installs dependencies and runs project scripts.\npackage.json describes the project, scripts and dependency ranges.\n"
     "For example, npm install express adds Express to dependencies. package-lock.json records the resolved versions."),
    (r"what is express(?: js)? and what are its main features",
     "Express is a Node.js framework for building web applications and APIs.\n"
     "It provides routing, middleware and request and response helpers. For example, app.get('/expenses', handler) handles GET requests to /expenses."),
    (r"(?:what is|define) middleware in express(?: js)?(?: and how does it work)?",
     "Express middleware is a function that runs during the request-response cycle. It receives req, res and next.\n"
     "Matching middleware runs in registration order. It can end the response or call next() to continue.\n"
     "For example, authentication middleware returns 401 for a missing token and calls next() after successful verification."),
    (r"(?:what is the difference between|compare|explain|how do|differentiate between) (?:the )?(?:http methods )?get post put patch (?:and )?delete(?: differ| in (?:http|rest|rest apis))?",
     "GET reads data. GET /expenses/42 retrieves expense 42.\nPOST submits data. POST /expenses creates a new expense.\n"
     "PUT /expenses/42 replaces the full expense representation.\nPATCH /expenses/42 changes selected fields, such as the amount.\nDELETE /expenses/42 removes it.\n"
     "GET, PUT and DELETE are idempotent. POST and PATCH are not guaranteed to be."),
    (r"(?:what is the difference between|compare|explain|how do|differentiate between) req params req query (?:and )?req body(?: differ)?(?: in express(?: js)?)?",
     "req.params holds named values from the route path.\nreq.query holds values after the question mark.\n"
     "req.body holds the parsed request payload.\n\n"
     'Example: PATCH /expenses/42?notify=true with JSON {"amount": 500}.\n'
     "For /expenses/:id, req.params.id is '42', req.query.notify is 'true' and req.body.amount is 500.\n"
     "Register express.json() before the route and validate all three inputs."),
    (r"what is asynchronous programming in javascript explain promises and async (?:and )?await",
     "Asynchronous JavaScript lets other work continue while an operation such as a database read is pending.\n"
     "A Promise starts pending and settles as fulfilled or rejected. An async function returns a Promise.\n"
     "await suspends that function until the Promise settles. A rejection throws at the await, so try/catch can handle it.\n"
     "For example, if await User.findByPk(id) rejects, an Express handler can catch the error and call next(err)."),
    (r"what is an orm (?:object relational mapper )?and why do we use it in backend development",
     "An ORM maps database tables to models and rows to objects. It reduces repetitive SQL and helps define relationships.\n"
     "For example, Sequelize translates User.findByPk(42) into a lookup by primary key."),
    (r"what are the (?:different )?types of (?:associations|relationships) in sql(?: explain them)?",
     "Relational databases model three common relationships.\n"
     "One-to-one uses a unique foreign key, such as Profile.userId.\n"
     "One-to-many lets multiple expenses reference the same user.\n"
     "Many-to-many uses a junction table, such as Enrollment with studentId and courseId."),
    (r"what are the (?:different )?types of associations in sequelize(?: explain them)?",
     "Sequelize has four association methods for three common relationship types.\n"
     "One-to-one: User.hasOne(Profile) and Profile.belongsTo(User). Make Profile.userId unique.\n"
     "One-to-many: User.hasMany(Expense) and Expense.belongsTo(User). Multiple expenses can share the same userId.\n"
     "Many-to-many: Student and Course each use belongsToMany through Enrollment, which holds both foreign keys."),
    (_DIFF + r"hasone (?:and|vs) belongsto(?: in sequelize)?",
     "hasOne places the foreign key on the target model. belongsTo places it on the source model.\n"
     "User.hasOne(Profile) and Profile.belongsTo(User) both point to Profile.userId. A unique constraint on that column enforces at most one profile per user."),
    (r"what are primary keys foreign keys and sql joins(?: explain their purpose)?",
     "A primary key uniquely identifies a row. A foreign key references a key in a related table. A JOIN combines rows using a condition.\n"
     "For example, orders.userId references users.id. An INNER JOIN returns matching users and orders. A LEFT JOIN from users also keeps users without orders, with NULL order columns."),
    (r"what (?:are the four parameters of|is) error handling middleware in express(?: js)?(?: and how is it different from regular middleware)?",
     "Express error middleware takes four arguments: (err, req, res, next). Regular middleware takes (req, res, next).\n"
     "Register the error handler after the routes. Calling next(err) skips ordinary middleware and forwards the error to an error handler.\n"
     "For example, a failed database query can be logged and returned as a generic 500 response."),
)


# Only accept complete comparison tasks. Preserve extra clauses for the model.
_LIST = re.compile(
    r"(?:(?:can|could|would) you )?(?:please )?"
    r"(?:what(?: is| are|s) the differences? between|how (?:do|are)|explain(?: the differences? between)?|"
    r"compare|differentiate(?: between)?|distinguish between|walk me through|when (?:do|should) (?:i|you) use) "
    r"(?:the )?(?:http (?:methods|verbs) )?(.+?)"
    r"(?: differ| different)?(?: in (?:express(?: js)?|http|rest(?: apis?)?))?"
    r"(?: with (?:an? )?(?:examples?|use cases?))?"
)
_METHODS = {
    "get": "GET reads a resource. GET /expenses/42 retrieves expense 42.",
    "post": "POST submits data. POST /expenses can create an expense and return its new ID.",
    "put": "PUT /expenses/42 replaces the full representation, including amount and category.",
    "patch": "PATCH /expenses/42 can update only the amount and leave the category unchanged.",
    "delete": "DELETE /expenses/42 removes that expense.",
    "head": "HEAD /expenses/42 requests the headers of a GET without the response body.",
    "options": "OPTIONS asks about communication options supported for a resource.",
}
_FIELDS = {
    "params": "req.params contains named path values. With /expenses/:id, req.params.id is '42'.",
    "query": "req.query contains query string values. Here req.query.notify is 'true', a string.",
    "body": "req.body contains the parsed payload. Here req.body.amount is 500, a number.",
}
_CLARIFY = "Please confirm the term"


def list_answer(key):
    match = _LIST.fullmatch(key)
    if not match:
        return ""
    words = [w for w in match[1].split() if w not in {"and", "vs", "versus", "or"}]
    if len(words) < 2:
        return ""
    if all(w in _METHODS for w in words):
        methods = list(dict.fromkeys(words))
        if len(methods) < 2:
            return ""
        rows = [_METHODS[m] for m in methods]
        if {"put", "patch"} <= set(methods):
            rows.append("PUT is idempotent. PATCH can be idempotent when setting a value, "
                        "but incrementing it twice changes the result twice.")
        return "\n".join(rows)
    if len(words) >= 4 and len(words) % 2 == 0 and all(
            w in {"req", "request", "rec"} for w in words[::2]):
        fields = list(dict.fromkeys(words[1::2]))
        if len(fields) >= 2 and all(f in _FIELDS for f in fields):
            url = "/expenses/42" if "params" in fields else "/expenses"
            if "query" in fields:
                url += "?notify=true"
            example = ('PATCH ' + url + ' with JSON {"amount": 500}'
                       if "body" in fields else 'GET ' + url)
            rows = ["Take " + example + ".", *(_FIELDS[f] for f in fields)]
            if "body" in fields:
                rows.append("Register express.json() before the route. Validate the inputs separately.")
            return "\n".join(rows)
        unknown = [f for f in fields if f not in _FIELDS]
        if len(unknown) == 1 and len(fields) >= 3 and unknown[0] in {"forams", "parms", "perms", "bodi", "quarry"}:
            return f"{_CLARIFY} ‘{unknown[0]}’. Did you mean req.params, req.query and req.body?"
    unknown = [w for w in words if w not in _METHODS]
    if len(set(words) & _METHODS.keys()) >= 2 and len(unknown) == 1:
        if unknown[0] in {"pud", "pach", "page", "push", "ged", "pet", "batch"}:
            return f"{_CLARIFY} ‘{unknown[0]}’. Which HTTP method did you mean?"
    return ""


def coverage_warnings(question, answer):
    """Check requested names only. Presence does not establish factual accuracy."""
    if answer.startswith(_CLARIFY):
        return ["Unclear technical term. Confirm the question"]
    q = question.lower()
    if not re.search(r"\b(?:difference|compare|explain|contrast|how|what|differentiate|distinguish)\b", q):
        return []
    terms = []
    for pattern in (r"\breq\.(?:params|query|body)\b",
                    r"\b(?:hasone|hasmany|belongsto(?:many)?)\b",
                    r"\b(?:inner|left|right|full)(?: outer)? join\b"):
        names = list(dict.fromkeys(re.findall(pattern, q)))
        if len(names) > 1:
            terms.extend(names)
    if re.search(r"\b(?:http|patch|post|delete)\b", q):
        methods = [m for m in _METHODS if re.search(rf"\b{m}\b", q)]
        if len(methods) >= 2 and not re.search(r"\bget (?:a|an|the|my|your)\b", q):
            terms.extend(methods)
    missing = [name for name in terms if not re.search(
        r"\b" + re.escape(name.replace(" outer join", " join")).replace(r"\ join", r"(?: outer)? join") + r"\b",
        answer, re.I)]
    return ["Missing comparison terms: " + ", ".join(missing)] if missing else []


def backend_answer(question):
    if re.search(r"[{}`;]|https?://", question):
        return ""
    key = re.sub(r"[\s.,?!/()\-]+", " ", question.lower()).strip()
    # Strip acknowledgments only at a clear speech transition.
    key = re.sub(r"^(?:good|right) .+? (?:moving on then|let's move to express|so let's dig into it) ", "", key)
    return next((answer for pattern, answer in _ANSWERS if re.fullmatch(pattern, key)), "") or list_answer(key)


def spoken_guidance(question, kind, requires_code):
    """Short constraints for new backend prompts that have no direct answer."""
    if requires_code or kind in {"coding", "sql", "debugging", "behavioral"}:
        return ""
    q = repair(question).lower()
    if not re.search(r"\b(?:express|sequelize|node\.?js|node\.js|middleware|npm|promise[s]?|async|await|"
                     r"orm|hasone|belongsto|patch|http|sql|joins?|foreign key|req\.)", q):
        return ""
    hints = ["Answer each requested part directly in spoken English. Start with the definition or distinction. "
             "Use one shared concrete example with its outcome on a new line. Skip repeated summaries, filler "
             "and unsupported personal claims. Respect explicit format and length requests."]
    if re.search(r"hasone|belongsto|foreign key|association", q):
        hints.append("Name the table and column. User.hasOne(Profile) and Profile.belongsTo(User) "
                     "both use Profile.userId. Enforce one-to-one with a unique constraint.")
    if "req." in q:
        hints.append("Use one request and trace each value from path, query string or parsed body to its exact Express property.")
    if re.search(r"\b(?:get|post|put|patch|delete)\b", q) and re.search(r"http|rest|patch|delete", q):
        hints.append("Use one resource URL. Distinguish full replacement from partial updates. Never invent HTTP verbs.")
    if re.search(r"middleware|validat|express\.json", q):
        hints.append("Separate body parsing from schema validation. Show when to respond, call next() or forward errors.")
    if re.search(r"promise|await", q):
        hints.append("Explain fulfillment and rejection. Await suspends the async function, not the whole event loop.")
    hints.append("For unfamiliar terms, ask a short clarification instead of guessing. "
                 "Give every requested item its own line and check that the example agrees with the definition.")
    return "\n" + " ".join(hints)
