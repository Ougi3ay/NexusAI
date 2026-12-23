import os
import sys
from typing import Annotated, TypedDict

from langchain_core.messages import AIMessageChunk, AnyMessage, HumanMessage
from langchain_core.tools import tool
from langchain_openai import ChatOpenAI
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import START, StateGraph, add_messages
from langgraph.prebuilt import ToolNode, tools_condition


class AgentState(TypedDict):
    messages: Annotated[list[AnyMessage], add_messages]


@tool
def multiply(a: int, b: int) -> int:
    """Multiply two integers together."""
    return a * b


tools = [multiply]

llm = ChatOpenAI(
    model=os.environ.get("MODEL_IDENTIFIER", "nvidia/nemotron-3-ultra-550b-a55b:free"),
    api_key=os.environ["OPENROUTER_API_KEY"],
    base_url="https://openrouter.ai/api/v1",
    temperature=0,
    max_tokens=1024,
    streaming=True,
).bind_tools(tools)


def call_model(state: AgentState) -> dict:
    response = llm.invoke(state["messages"])
    return {"messages": [response]}


builder = StateGraph(AgentState)
builder.add_node("agent", call_model)
builder.add_node("tools", ToolNode(tools))

builder.add_edge(START, "agent")
builder.add_conditional_edges("agent", tools_condition)
builder.add_edge("tools", "agent")

memory = MemorySaver()
graph = builder.compile(checkpointer=memory)

config = {"configurable": {"thread_id": "demo-1"}, "recursion_limit": 25}

print("Multi-turn streaming chat started. Type 'exit' to quit.\n")
while True:
    user_input = input("You: ").strip()
    if not user_input:
        continue
    if user_input.lower() in {"exit", "quit"}:
        break

    sys.stdout.write("AI: ")
    sys.stdout.flush()

    printed_any = False
    for message_chunk, metadata in graph.stream(
        {"messages": [HumanMessage(content=user_input)]},
        config=config,
        stream_mode="messages",
    ):
        # Skip tool outputs so only the assistant's streamed tokens print
        if metadata.get("langgraph_node") == "tools":
            continue
        if isinstance(message_chunk, AIMessageChunk) and message_chunk.content:
            text = (
                message_chunk.content
                if isinstance(message_chunk.content, str)
                else "".join(
                    b.get("text", "")
                    for b in message_chunk.content
                    if isinstance(b, dict) and b.get("type") == "text"
                )
            )
            if text:
                printed_any = True
                sys.stdout.write(text)
                sys.stdout.flush()

    if not printed_any:
        sys.stdout.write("(no visible tokens — check max_tokens or reasoning budget)")
    print("\n")