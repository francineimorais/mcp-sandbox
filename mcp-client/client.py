import asyncio
import json
import os
import sys
from typing import Optional
from contextlib import AsyncExitStack

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from anthropic import Anthropic
from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()  # load environment variables from .env

PROVIDER = os.getenv("LLM_PROVIDER", "anthropic").lower()
ANTHROPIC_MODEL = os.getenv("ANTHROPIC_MODEL", "claude-sonnet-5-6")
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434/v1")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen2.5")


class MCPClient:
    def __init__(self):
        # Initialize session and client objects
        self.session: Optional[ClientSession] = None
        self.exit_stack = AsyncExitStack()
        self.provider = PROVIDER

        if self.provider == "anthropic":
            self.model = ANTHROPIC_MODEL
            self.llm = Anthropic()
        elif self.provider == "ollama":
            self.model = OLLAMA_MODEL
            # Ollama exposes an OpenAI-compatible endpoint; api_key is unused but required by the SDK.
            self.llm = OpenAI(base_url=OLLAMA_BASE_URL, api_key="ollama")
        else:
            raise ValueError(
                f"Unknown LLM_PROVIDER '{self.provider}'. Use 'anthropic' or 'ollama'."
            )

    async def connect_to_server(self, server_script_path: str):
        """Connect to an MCP server

        Args:
            server_script_path: Path to the server script (.py or .js)
        """
        is_python = server_script_path.endswith('.py')
        is_js = server_script_path.endswith('.js')
        if not (is_python or is_js):
            raise ValueError("Server script must be a .py or .js file")

        command = "python" if is_python else "node"
        server_params = StdioServerParameters(
            command=command,
            args=[server_script_path],
            env=None
        )

        stdio_transport = await self.exit_stack.enter_async_context(stdio_client(server_params))
        self.stdio, self.write = stdio_transport
        self.session = await self.exit_stack.enter_async_context(ClientSession(self.stdio, self.write))

        await self.session.initialize()

        # List available tools
        response = await self.session.list_tools()
        tools = response.tools
        print(f"\nUsing provider '{self.provider}' with model '{self.model}'")
        print("Connected to server with tools:", [tool.name for tool in tools])

    async def process_query(self, query: str) -> str:
        """Process a query using the configured LLM provider and available tools"""
        if self.provider == "anthropic":
            return await self._process_query_anthropic(query)
        return await self._process_query_openai_compatible(query)

    async def _process_query_anthropic(self, query: str) -> str:
        messages = [
            {
                "role": "user",
                "content": query
            }
        ]

        response = await self.session.list_tools()
        available_tools = [{
            "name": tool.name,
            "description": tool.description,
            "input_schema": tool.inputSchema
        } for tool in response.tools]

        final_text = []

        while True:
            response = self.llm.messages.create(
                model=self.model,
                max_tokens=16000,
                messages=messages,
                tools=available_tools
            )

            final_text.extend(
                block.text for block in response.content if block.type == "text"
            )

            if response.stop_reason != "tool_use":
                # Anything but a normal end means the answer may be incomplete
                if response.stop_reason != "end_turn":
                    final_text.append(f"[Stopped early: {response.stop_reason}]")
                break

            # Send back the whole assistant turn, including the tool_use blocks
            messages.append({"role": "assistant", "content": response.content})

            # One tool_result per tool_use, all in a single user message
            tool_results = []
            for block in response.content:
                if block.type != "tool_use":
                    continue

                result = await self.session.call_tool(block.name, block.input)
                final_text.append(f"[Calling tool {block.name} with args {block.input}]")

                tool_results.append({
                    "type": "tool_result",
                    "tool_use_id": block.id,
                    "content": "\n".join(
                        item.text for item in result.content if hasattr(item, "text")
                    ),
                    "is_error": result.isError
                })

            messages.append({"role": "user", "content": tool_results})

        return "\n".join(final_text)

    async def _process_query_openai_compatible(self, query: str) -> str:
        """Process a query against an OpenAI-compatible endpoint (e.g. Ollama)."""
        messages = [
            {
                "role": "user",
                "content": query
            }
        ]

        response = await self.session.list_tools()
        available_tools = [{
            "type": "function",
            "function": {
                "name": tool.name,
                "description": tool.description,
                "parameters": tool.inputSchema
            }
        } for tool in response.tools]

        completion = self.llm.chat.completions.create(
            model=self.model,
            messages=messages,
            tools=available_tools
        )

        final_text = []

        while True:
            message = completion.choices[0].message

            if message.content:
                final_text.append(message.content)

            if not message.tool_calls:
                break

            messages.append({
                "role": "assistant",
                "content": message.content,
                "tool_calls": [tc.model_dump() for tc in message.tool_calls]
            })

            for tool_call in message.tool_calls:
                tool_name = tool_call.function.name
                tool_args = json.loads(tool_call.function.arguments or "{}")

                # Execute tool call
                result = await self.session.call_tool(tool_name, tool_args)
                final_text.append(f"[Calling tool {tool_name} with args {tool_args}]")

                tool_output = "\n".join(
                    block.text for block in result.content if hasattr(block, "text")
                )
                messages.append({
                    "role": "tool",
                    "tool_call_id": tool_call.id,
                    "content": tool_output
                })

            # Get next response with the tool result in context
            completion = self.llm.chat.completions.create(
                model=self.model,
                messages=messages,
                tools=available_tools
            )

        return "\n".join(final_text)

    async def chat_loop(self):
        """Run an interactive chat loop"""
        print("\nMCP Client Started!")
        print("Type your queries or 'quit' to exit.")

        while True:
            try:
                query = input("\nQuery: ").strip()

                if query.lower() == 'quit':
                    break

                response = await self.process_query(query)
                print("\n" + response)

            except Exception as e:
                print(f"\nError: {str(e)}")

    async def cleanup(self):
        """Clean up resources"""
        await self.exit_stack.aclose()

async def main():
    if len(sys.argv) < 2:
        print("Usage: python client.py <path_to_server_script>")
        sys.exit(1)

    client = MCPClient()
    try:
        await client.connect_to_server(sys.argv[1])
        await client.chat_loop()
    finally:
        await client.cleanup()

if __name__ == "__main__":
    asyncio.run(main())
