"""
The actual Agno agent: picks the LLM based on LLM_PROVIDER/LLM_MODEL (never
hard-coded to one provider), and gives it every tool built so far. This is
where course_tools, admission_tools, application_tools, and the
recommendation engine actually become something a student can talk to.
"""

from agno.agent import Agent
from agno.db.postgres import PostgresDb

from app.config import settings
from app.agents.prompts import AGENT_DESCRIPTION, SCOPE_AND_PRIORITY_RULES
from app.agents.instructions import (
    TRUTHFULNESS_RULES,
    TOOL_SELECTION_RULES,
    RECOMMENDATION_RULES,
    PRICING_RULES,
    DISCOUNT_AND_ESCALATION_RULES,
    SALES_AND_REGISTRATION_RULES,
    STYLE_RULES,
)

from app.tools import course_tools, admission_tools, application_tools, escalation_tools, sales_tools
from app.services.recommendation import recommend_courses
from app.services.course_reasoning import reason_about_course_fit


def _build_db_url() -> str:
    return (
        f"postgresql+psycopg2://{settings.db_user}:{settings.db_password}"
        f"@{settings.db_host}:{settings.db_port}/{settings.db_name}"
    )


# One shared connection setup for Agno's own session storage -- built once,
# reused by every agent instance, so we're not opening a new connection
# pool on every request.
_agent_db = PostgresDb(db_url=_build_db_url())

# The full instruction set: the top-priority rules from prompts.py, then
# every detailed group from instructions.py. Order matters a little (Agno
# numbers these for the model in list order) but not a lot -- scope and
# customer-first come first since every other rule assumes they're
# already being followed.
AGENT_INSTRUCTIONS = (
    SCOPE_AND_PRIORITY_RULES
    + TRUTHFULNESS_RULES
    + TOOL_SELECTION_RULES
    + RECOMMENDATION_RULES
    + PRICING_RULES
    + DISCOUNT_AND_ESCALATION_RULES
    + SALES_AND_REGISTRATION_RULES
    + STYLE_RULES
)


def _build_model():
    """
    Only imports the SDK for whichever provider is actually configured --
    each provider is a separate optional package (e.g. anthropic needs its
    own package installed), so importing all of them unconditionally would
    break setups that only installed one.
    """
    provider = settings.llm_provider.lower()

    if provider == "openai":
        from agno.models.openai import OpenAIChat
        return OpenAIChat(id=settings.llm_model)

    if provider == "anthropic":
        from agno.models.anthropic import Claude
        return Claude(id=settings.llm_model)

    if provider == "google":
        from agno.models.google import Gemini
        return Gemini(id=settings.llm_model)

    raise ValueError(
        f"Unsupported LLM_PROVIDER '{settings.llm_provider}'. "
        f"Expected 'openai', 'anthropic', or 'google'."
    )


def build_agent(session_id: str) -> Agent:
    """One agent per conversation -- session_id ties it to that
    conversation's history on Agno's side. Business-critical state
    (sales stage, in-progress application) still lives in agents/state.py,
    not just in what the LLM remembers."""
    return Agent(
        model=_build_model(),
        db=_agent_db,
        description=AGENT_DESCRIPTION,
        instructions=AGENT_INSTRUCTIONS,
        session_id=session_id,
        add_history_to_context=True,
        num_history_runs=10,
        markdown=False,
        tools=[
            course_tools.get_course_price,
            course_tools.get_course_hours,
            course_tools.get_course_eligibility,
            course_tools.get_course_outline,
            course_tools.search_courses,
            course_tools.search_courses_by_category,
            course_tools.list_cheapest_courses,
            course_tools.list_branches_by_region,
            course_tools.find_course_locations,
            course_tools.check_course_prerequisites,
            course_tools.compare_courses,
            course_tools.list_courses_with_age_requirement,
            course_tools.list_courses_with_eligibility_requirements,
            admission_tools.get_registration_requirements,
            admission_tools.check_online_eligibility,
            admission_tools.get_certificate_info,
            admission_tools.get_certificate_policy_summary,
            admission_tools.get_college_contact_info,
            application_tools.create_application,
            application_tools.update_application,
            application_tools.check_application_status,
            application_tools.open_registration_form,
            # Session-bound so every escalation this conversation creates is
            # guaranteed to carry the real session_id (and falls back to
            # this session's real known name/mobile) -- never left to the
            # model to remember to pass. See escalation_tools.py.
            escalation_tools.build_session_bound_escalate_to_human(session_id),
            sales_tools.apply_discount,
            recommend_courses,
            reason_about_course_fit,
        ],
    )
