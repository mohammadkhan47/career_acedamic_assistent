
from typing import TypedDict
from langgraph.graph import StateGraph, START, END

from app.agents.cv_profile_agent import extract_cv_profile


class CVWorkflowState(TypedDict, total=False):
    cv_text: str
    profile: dict


def create_cv_workflow(llm):

    def profile_node(state):
        print("Running CV Profile Agent...")

        profile = extract_cv_profile(
            llm,
            state["cv_text"]
        )

        return {"profile": profile}

    builder = StateGraph(CVWorkflowState)

    builder.add_node("profile_agent", profile_node)

    builder.add_edge(START, "profile_agent")
    builder.add_edge("profile_agent", END)

    return builder.compile()
