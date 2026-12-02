"""
SUPERSEDED -- not imported anywhere, kept only so the module path doesn't
silently disappear if something external still references it.

This file predates the actual build of the conversational application
flow. The real thing lives in app/tools/application_tools.py
(create_application, update_application, check_application_status,
open_registration_form), called directly by the agent -- see
agents/instructions.py's SALES_AND_REGISTRATION_RULES for the behavioral
rules around it. Safe to delete once confirmed nothing external imports
this path.
"""
