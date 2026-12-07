from langgraph.graph import END, StateGraph

from app.agents.nodes.draft_sar_node import draft_sar_node
from app.agents.nodes.fact_check_node import fact_check_node, route_after_fact_check
from app.agents.nodes.gather_node import gather_node
from app.agents.state import InvestigationState

# 1. StateGraph initialize karo InvestigationState ke saath
builder = StateGraph(InvestigationState)

# 2. Teeno nodes register karo
builder.add_node("gather", gather_node)
builder.add_node("draft_sar", draft_sar_node)
builder.add_node("fact_check", fact_check_node)

# 3. Edges (flow) connect karo: gather -> draft_sar -> fact_check -> (END ya wapas draft_sar)
builder.set_entry_point("gather")
builder.add_edge("gather", "draft_sar")
builder.add_edge("draft_sar", "fact_check")
builder.add_conditional_edges(
    "fact_check",
    route_after_fact_check,
    {"draft_sar": "draft_sar", END: END},## what this basically doing is check that the drafted sar is fact checked or not if not then it will go back to draft sar and if it is fact checked then it will go to end
)

# 4. Final runnable graph compile karo
investigation_graph = builder.compile()