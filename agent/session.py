# Security: the customer's email is bound to the session and can only come from a user message.
import re

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")


class Session:
    def __init__(self, db_path):
        self.db_path = db_path
        self.bound_email = None           # set by identify_customer (from a user message)
        self.bound_customer_id = None
        self.user_emails = set()          # emails the user typed — the only trusted source for identity
        # Test hook: when True, the next confirmed write fails once (simulated transient error).
        self.fail_next_write = False

    def note_user_text(self, text):
        for m in EMAIL_RE.findall(text or ""):
            self.user_emails.add(m.lower())
