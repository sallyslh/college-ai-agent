"""
SUPERSEDED -- not imported anywhere, kept only so the module path doesn't
silently disappear if something external still references it.

The real logged-in student experience lives in api/account.py (mounted at
/me: applications, progress, recommendations) plus api/auth.py (signup/
login) and database/repositories/students.py (the actual queries). Safe
to delete this file once confirmed nothing external imports this path.
"""
