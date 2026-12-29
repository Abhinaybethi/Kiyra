"""Topic retrieval from the owner's reported Expense Tracker implementation.

These are implementation notes, not an audit of the deployed service.
Never load the evaluation PDF or previous generated answers as facts.
"""
import re

from realtime.portfolio import matches, selected

STACK = ("Expense Tracker uses vanilla JavaScript and HTML/CSS, Express on Node.js, "
         "Sequelize and MySQL. Users manage daily expenses, test Cashfree sandbox premium checkout and download reports.")
# A topic can match many phrasings. Order specific topics before broad ones.
TOPICS = {
    "node": (r"node\.?js(?! application)|event loop",
        "Node.js runs JavaScript on V8. During database I/O the event loop can serve other requests. "
        "Synchronous CPU-heavy work still blocks the main thread."),
    "mvc": (r"mvc", "Sequelize models represent data, HTML and vanilla JavaScript implement views, "
        "and Express routes dispatch to controllers after middleware."),
    "patterns": (r"(?:microservices?|monolithic) architecture",
        "A monolith deploys as one unit and can contain separate modules. Microservices can deploy independently "
        "and communicate via APIs or messages. Expense Tracker is a modular monolith."),
    "rds": (r"rds", "Amazon RDS is a managed relational database service. The engine here is MySQL. "
        "Express connects from EC2 over TLS with a restricted database user."),
    "security": (r"security groups?", "Security groups are stateful firewalls attached to resources. "
        "Restrict SSH to the developer IP and allow database access from the application security group."),
    "totals": (r"leaderboard|total expenses?|expense totals?|performance problem|accurate totals?",
        "Originally the leaderboard aggregated expenses repeatedly. It now sorts by users.total_expense. "
        "Create adds the amount, delete subtracts it, edit applies new minus old. "
        "Update both records in one transaction, locking user before expense. Reads get cheaper at the cost of more write logic."),
    "transaction": (r"commit and rollback|database transaction|acid|race condition|locks?|transactions",
        "In SQL, commit persists the changes and rollback discards uncommitted writes. "
        "An expense and its user total change together. Row locks protect against lost updates. "
        "ACID covers atomic changes, valid state, concurrent isolation and durability after commit."),
    "hashing": (r"hash reset tokens?",
        "Hashing prevents a database leak from disclosing usable reset links. Hash the submitted token "
        "and compare it with the stored hash before allowing a password change."),
    "reset": (r"forgot.?password|reset tokens?|token reuse|old jwts?|invalidate.*jwt|brevo|password reset",
        "Brevo delivers a password reset link. Return a generic response. Store only the random token's hash "
        "and a 15-minute expiry so a leaked database does not disclose usable links. Validate and consume once "
        "in a transaction. Increment passwordVersion and reject JWTs with an older version on the server."),
    "auth": (r"jwt|authentication|login|sign.?up|registration|user.?id|authenticated|auth.*tokens?|bcrypt|passwords?|own expenses",
        "Validate registration, enforce unique email and store a salted bcrypt hash. Compare on login. "
        "Server signs JWTs and checks signature, expiry and password version on requests. Header, payload and signature. "
        "Signing does not encrypt claims. Authentication uses a cookie with CSRF checks. "
        "Use verified identity plus expense ID for ownership because clients can change submitted IDs."),
    "payments": (r"cashfree|payments?|premium|sandbox|checkout",
        "Cashfree sandbox only. Store a pending order for the user, start checkout with the payment session, "
        "verify order, owner, amount, currency and success with Cashfree on the server. "
        "Grant premium once after verification. Failed or unknown results grant nothing. Reconcile timeouts before retrying."),
    "reports": (r"reports?|presigned|pre-signed|s3|csv",
        "Verify authentication, premium and report ownership. Store CSV files privately in S3 and report metadata in MySQL. "
        "Issue five-minute signed download URLs. Anyone holding the URL can use it until expiry. "
        "Escape CSV delimiters and quotes and prefix formula-like values with an apostrophe."),
    "pagination": (r"pagination|localstorage|limit and offset|indexing",
        "Validate page sizes 5, 8, 10, 20, 30, 40 or 50. Reset to page one when size changes. "
        "Restore page size per account from localStorage, default 10. Offset is (page - 1) times limit. "
        "The MySQL index on user_id, created_at and id supports owner filtering and stable ordering."),
    "ai": (r"ai|embeddings?|minilm|local model|categori[sz]\w*|machine learning",
        "Local expense categorization parses the amount and compares description embeddings by semantic similarity. "
        "User corrections personalize results. Xenova/all-MiniLM-L6-v2 is a compact transformer producing "
        "384-dimensional embeddings via quantized ONNX on CPU. AI is disabled on EC2 due to RAM and disk pressure."),
    "memory": (r"out.of.memory|oom|memory failure|npm ci",
        "npm ci was killed on the small EC2 instance and rollback failed. Added swap, limited install memory "
        "and concurrency, avoided unnecessary ONNX GPU downloads and reused or staged dependencies."),
    "delivery": (r"jenkins|pipeline|scm|polling|tested commit|test fails|deployment rollback|ci/cd",
        "Jenkins runs on Windows and polls Git roughly every five minutes. Check Node 22 and run five tests "
        "on an isolated database. Failure skips deployment. Capture git rev-parse HEAD, verify the checkout SHA, "
        "lock deployment, deploy that exact SHA via SSH, restart PM2 and verify HTTPS. Restore the prior revision "
        "and dependencies on readiness failure. Changed-dependency rollback was mock-tested only."),
    "dns": (r"duckdns|dns|certificate|tls|https",
        "DuckDNS points a subdomain to the EC2 public IP and needs updating if that IP changes. "
        "Certbot uses a webroot challenge for Let's Encrypt. Scheduled renewal validates and reloads Nginx."),
    "status": (r"http status codes?",
        "Use 200 for successful reads and updates, 201 for creation, 400 for invalid input, "
        "401 for missing authentication, 404 for missing resources and 500 for unexpected errors."),
    "deployment": (r"deploy\w*|ec2|rds|pm2|nginx|reverse proxy|security groups?|architecture|technology stack|tech stack",
        "The modular monolith deploys as one Express application on Ubuntu EC2. Nginx terminates HTTPS and proxies "
        "to localhost port 3000. PM2 supervises one process so restarts can briefly interrupt service. "
        "RDS manages MySQL. Security groups are stateful resource firewalls. Jenkins automates tested deployments."),
    "data": (r"schema|primary keys?|foreign keys?|one.to.many|mysql|sequelize|orm|expense crud|mvc",
        "HTML and browser JavaScript render views. Express routes call middleware and controllers. Sequelize models "
        "map to MySQL. A user owns many expenses, payment orders, reports and reset requests. A primary key is unique "
        "and non-null. The expense user ID is a foreign key to its owner."),
    "http": (r"middleware|status codes?|asynchronous operations|express|node\.?js",
        "Express middleware receives req, res, next. Respond or call next(). Unexpected errors go to "
        "(err, req, res, next) after routes. Await database calls and roll back failed transactions. "
        "Use 201 for creation, 200 for reads, 400 for invalid input, 401 for missing authentication, 404 for missing resources, 500 for unexpected errors."),
    "scaling": (r"scal(?:ing|e)|thousands of users",
        "Vertical scaling gives one machine more resources. Horizontal scaling adds instances. "
        "Proposed only: measure bottlenecks, tune indexes and consider stateless instances behind a load balancer."),
    "overview": (r"individual contributions?|your role|choose this project|your project|expense tracker",
        "The goal was to practice the full development lifecycle through daily spending management. "
        "Work included implementing and testing features with coding assistance, configuring AWS and diagnosing deployment failures."),
}
RULES = {k: re.compile(r"\b(?:" + pattern + r")\b", re.I) for k, (pattern, _) in TOPICS.items()}


def lookup(keys, brief, question, turns=(), followup=False):
    keys = selected(keys)
    if "expense" not in keys:
        return ()
    explicit = matches(question)
    if explicit and explicit != ["expense"]:
        return ()
    if (re.search(r"\b(?:compare|vs|versus|instead of|alternatives? to)\b", question, re.I)
            and UNSUPPORTED.search(question)):
        return ()
    if not explicit:
        focus = matches(brief or "")
        if (focus or keys != ("expense",)) and focus != ["expense"]:
            return ()
        if turns and any(key != "expense" for key in matches(turns[-1].question)) and followup:
            return ()
    if re.search(r"\b(?:git|github)\b", question, re.I) and not re.search("deploy|jenkins", question, re.I):
        return ()
    topics = [k for k, pattern in RULES.items() if pattern.search(question)]
    if "overview" in topics and len(topics) > 1:
        topics.remove("overview")
    if not topics and (followup or re.search(r"\b(it|that|this|those|there)\b", question, re.I)):
        for turn in reversed(turns[-2:]):
            if matches(turn.question) not in ([], ["expense"]):
                break
            topics = [k for k, pattern in RULES.items() if pattern.search(turn.question)]
            if topics or not turn.followup:
                break
    if not topics and explicit:
        topics = ["overview"]
    return tuple(topics[:2])


def facts(topics):
    return STACK + "\n" + "\n".join(TOPICS[k][1] for k in topics)


def prompt(question, topics, previous):
    system = ("Answer the current question directly in conversational English. Only the notes establish project facts. "
              "Do not invent technologies, numbers, results or personal experience. State gaps briefly. "
              "For definitions give a complete definition first, then a mechanism and one relevant example. "
              "For implementation explain the decision and its effect. Cover every part in under 100 words. "
              "Separate ideas with line breaks. Avoid filler and labels.")
    from realtime.formatting import definition_topics
    names = definition_topics(question)
    if names:
        system += " Cover " + ", ".join(names) + "."
    if any(key != "expense" for key in matches(previous)):
        previous = ""
    prior = ("\nPrevious question for context only: " + previous[:300]) if previous else ""
    labels = "\nTopics: " + ", ".join(names) if names else ""
    return system, f"Project notes:\n{facts(topics)}{prior}{labels}\nCurrent question: {question}"


UNSUPPORTED = re.compile(
    r"\b(?:react(?:\.js)?|mongodb|flask|scikit.learn|silero|whisper|elastic beanstalk|m5\.large|"
    r"websockets?|priority support|llama|1.bit model|bank account|finance team)\b|"
    r"\d+(?:\.\d+)?\s*%|\bfrom \d+ to \d+\b", re.I)
CONFLICTS = {
    "totals": r"spreadsheet",
    "security": r"network access control list|traffic to and from a subnet",
    "reports": r"limited to that user|valid formula|password.protected directory",
    "data": r"payments are associated with expenses|expense can have associated payments",
    "deployment": r"(?:our project|our app|expense tracker|we|i) (?:uses?|built|chose|using|is) (?:a )?microservices?",
    "payments": r"bcrypt|salting",
    "transaction": r"\bgit\b|version control systems?|codebase",
    "status": r"200.{0,45}creat",
    "hashing": r"log out|session management|logged in",
    "auth": r"client (?:checks|verifies|validates)|encrypted (?:databases?|column)|confirmation link",
    "rds": r"rds is (?:an? )?(?:relational database management system|database engine)",
    "reset": r"no account was found|email (?:was )?not found|(?:set|chang|updat)\w* (?:their |the )?expir\w* (?:time )?to",
    "dns": r"masking|privacy.focused|volunteer.operated",
    "ai": r"compliance|unauthorized access|healthcare",
    "scaling": r"vertical scaling.{0,140}add(?:ing|s)? more servers|^details: adding more servers",
}


def conflict(text, topics):
    if re.search(r"\b(?:instead of|rather than|unlike|does not use|did not use|do not use)\b", text, re.I):
        return False
    return bool(UNSUPPORTED.search(text) or any(
        k in CONFLICTS and re.search(CONFLICTS[k], text, re.I | re.S) for k in topics))


async def guarded(stream, topics, warnings):
    """Check complete sentences across arbitrary token boundaries before display."""
    if not topics:
        async for token in stream:
            yield token
        return
    pending = ""
    async for token in stream:
        pending += token
        while boundary := re.search(r"(?<=[.!?])\s+|\n+", pending):
            sentence, pending = pending[:boundary.end()], pending[boundary.end():]
            if conflict(sentence.strip(), topics):
                warnings.append("Project claim replaced with selected notes")
                yield TOPICS[topics[0]][1]
                return
            yield sentence
    if pending and conflict(pending, topics):
        warnings.append("Project claim replaced with selected notes")
        pending = TOPICS[topics[0]][1]
    if pending:
        yield pending
