"""LangGraph 图装配：接入层只认这张图，不感知节点内部。"""

from langgraph.graph import END, START, StateGraph

from app.deps import Deps
from app.orchestration.nodes import after_agent, after_prefilter, after_route, build_nodes
from app.state import ChatState
from app.tools import build_registry


def build_graph(deps: Deps):
    nodes = build_nodes(deps.llm, build_registry(deps), deps.approvals, deps.metrics)
    graph = StateGraph(ChatState)
    for name, node in nodes.items():
        graph.add_node(name, node)

    graph.add_edge(START, "prefilter")
    graph.add_conditional_edges("prefilter", after_prefilter, {"respond": "respond", "route": "route"})
    graph.add_conditional_edges("route", after_route, {"clarify": "clarify", "agent": "agent"})
    graph.add_edge("clarify", "respond")
    graph.add_conditional_edges("agent", after_agent, {"approval": "approval", "respond": "respond"})
    graph.add_edge("approval", "respond")
    graph.add_edge("respond", END)
    return graph.compile(checkpointer=deps.checkpointer)
