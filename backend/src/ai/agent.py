from langchain_openai import ChatOpenAI
from langgraph.graph import END, START, StateGraph

from src.ai.config import agent_settings
from src.ai.utils.nodes.build_requirements_node import build_requirements_node
from src.ai.utils.nodes.fetch_weather_node import fetch_weather_node
from src.ai.utils.nodes.finalize_draft_node import finalize_draft_node
from src.ai.utils.nodes.generate_draft_node import generate_draft_node
from src.ai.utils.nodes.handle_unresolved_node import handle_unresolved_node
from src.ai.utils.nodes.load_context_node import load_context_node
from src.ai.utils.nodes.repair_draft_node import repair_draft_node
from src.ai.utils.nodes.route_after_validation import route_after_validation
from src.ai.utils.nodes.validate_draft_node import validate_draft_node
from src.ai.utils.nodes.validate_inputs_node import validate_inputs_node
from src.ai.utils.state import PackingState

model = ChatOpenAI(
    model="gpt-6-luna",
    api_key=agent_settings.openai_api_key,
    use_responses_api=True,
    reasoning={"effort": "low"},
    max_completion_tokens=4096,
    timeout=60,
    max_retries=2,
)

agent_builder = StateGraph(PackingState)

agent_builder.add_node("load_context", load_context_node)
agent_builder.add_node("validate_inputs", validate_inputs_node)
agent_builder.add_node("fetch_weather", fetch_weather_node)
agent_builder.add_node("build_requirements", build_requirements_node)
agent_builder.add_node("generate_draft", generate_draft_node)
agent_builder.add_node("validate_draft", validate_draft_node)
agent_builder.add_node("repair_draft", repair_draft_node)
agent_builder.add_node("finalize_draft", finalize_draft_node)
agent_builder.add_node("handle_unresolved", handle_unresolved_node)

agent_builder.add_edge(START, "load_context")
agent_builder.add_edge("load_context", "validate_inputs")
agent_builder.add_edge("validate_inputs", "fetch_weather")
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

packet_agent = agent_builder.compile()
