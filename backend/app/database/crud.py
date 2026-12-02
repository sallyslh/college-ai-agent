"""
SUPERSEDED -- not imported anywhere, kept only so the module path doesn't
silently disappear if something external still references it.

The planned "one generic CRUD layer" approach didn't happen; instead each
domain got its own repository module under database/repositories/
(courses.py, students.py, applications.py, branches.py, conversations.py,
escalations.py, progress.py), each with functions specific to what that
domain actually needs. Safe to delete this file once confirmed nothing
external imports this path.
"""
