from langgraph.graph import END, START, StateGraph

from src.ai.runtime import PackingContext
from src.ai.utils.nodes.build_requirements_node import build_requirements_node
from src.ai.utils.nodes.fetch_weather_node import fetch_weather_node
from src.ai.utils.nodes.finalize_draft_node import finalize_draft_node
from src.ai.utils.nodes.generate_draft_node import generate_draft_node
from src.ai.utils.nodes.handle_unresolved_node import handle_unresolved_node
from src.ai.utils.nodes.load_context_node import load_context_node
from src.ai.utils.nodes.repair_draft_node import repair_draft_node
from src.ai.utils.nodes.route_after_validation import route_after_validation
from src.ai.utils.nodes.validate_draft_node import validate_draft_node
from src.ai.utils.nodes.validate_inputs_node import (
    route_after_inputs,
    validate_inputs_node,
)
from src.ai.utils.state import PackingInput, PackingState


def build_packing_agent(
    *,
    load_context=load_context_node,
    fetch_weather=fetch_weather_node,
):
    agent_builder = StateGraph(
        PackingState, input_schema=PackingInput, context_schema=PackingContext
    )

    agent_builder.add_node("load_context", load_context)
    agent_builder.add_node("validate_inputs", validate_inputs_node)
    agent_builder.add_node("fetch_weather", fetch_weather)
    agent_builder.add_node("build_requirements", build_requirements_node)
    agent_builder.add_node("generate_draft", generate_draft_node)
    agent_builder.add_node("validate_draft", validate_draft_node)
    agent_builder.add_node("repair_draft", repair_draft_node)
    agent_builder.add_node("finalize_draft", finalize_draft_node)
    agent_builder.add_node("handle_unresolved", handle_unresolved_node)

    agent_builder.add_edge(START, "load_context")
    agent_builder.add_edge("load_context", "validate_inputs")
    agent_builder.add_conditional_edges(
        "validate_inputs",
        route_after_inputs,
        {"fetch_weather": "fetch_weather", "end": END},
    )
    agent_builder.add_edge("fetch_weather", "build_requirements")
    agent_builder.add_edge("build_requirements", "generate_draft")
    agent_builder.add_edge("generate_draft", "validate_draft")
    agent_builder.add_conditional_edges(
        "validate_draft",
        route_after_validation,
        {
            "finalize_draft": "finalize_draft",
            "repair_draft": "repair_draft",
            "handle_unresolved": "handle_unresolved",
        },
    )
    agent_builder.add_edge("repair_draft", "validate_draft")
    agent_builder.add_edge("finalize_draft", END)
    agent_builder.add_edge("handle_unresolved", END)

    packing_agent = agent_builder.compile()
    return packing_agent

packing_agent = build_packing_agent()

async def run_packing_agent(trip_id: int, *, context: PackingContext) -> PackingState:
    """Run once from the saved form. Missing inputs end the run without dialogue.

    The caller supplies the authenticated user and a request-scoped DB session.
    Call again with a fresh input after editing the trip; there is no resume loop.
    """
    request = PackingInput(trip_id=trip_id)
    output = await packing_agent.ainvoke(request, context=context)
    return PackingState.model_validate(output)
