import re

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")


class Session:
    def __init__(self, db_path):
        self.db_path = db_path
        self.bound_email = None
        self.bound_customer_id = None
        self.user_emails = set()
        self.fail_next_write = False

    def note_user_text(self, text):
        for m in EMAIL_RE.findall(text or ""):
            self.user_emails.add(m.lower())
