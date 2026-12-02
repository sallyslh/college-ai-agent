"""
SUPERSEDED -- not imported anywhere, kept only so the module path doesn't
silently disappear if something external still references it.

The real, live connection setup is database/session.py (SQLAlchemy engine
+ session factory, reading from app/config.py's settings) -- that's what
every repository in database/repositories/ actually uses. Safe to delete
this file once confirmed nothing external imports this path.
"""
