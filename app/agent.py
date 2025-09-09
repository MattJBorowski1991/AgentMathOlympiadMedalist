import os

from collections.abc import AsyncIterable
from typing import Any, Literal

import httpx

from langchain_core.messages import AIMessage, ToolMessage, HumanMessage
from langchain_core.tools import tool
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_openai import ChatOpenAI
from langgraph.checkpoint.memory import MemorySaver
from langgraph.prebuilt import create_react_agent
from pydantic import BaseModel

memory = MemorySaver()

class YourAgent:
    def __init__(self):
        # Initializing the model. This step alone does not guarantee access.
        self.model_flash = ChatGoogleGenerativeAI(
            model="gemini-2.5-flash",
            max_tokens=30000,
            temperature=0.1,
        )
        self.model_pro = ChatGoogleGenerativeAI(
            model="gemini-2.5-pro",
            max_tokens=30000,
            temperature=0.1,
        )

    def test_model_access(self, model_name: str) -> bool:
        """
        Tests if the specified model is accessible via the API.
        Args:
            model_name: The name of the model to test (e.g., "gemini-2.5-pro").
        Returns:
            True if the model is accessible, False otherwise.
        """
        print(f"Testing access to model: **{model_name}**...")
        try:
            # Create a temporary model instance for the test
            test_model = ChatGoogleGenerativeAI(model=model_name)
            # Attempt a simple test call
            test_model.invoke([HumanMessage(content="Hello, world!")])
            print(f"✅ Success! You have access to **{model_name}**.")
            return True
        except Exception as e:
            # If an error occurs, it means you don't have access
            print(f"❌ Error: You do not have access to **{model_name}**.")
            print(f"The error was: {e}")
            return False

# Example usage
agent = YourAgent()

# Test Gemini 2.5 Pro access
can_use_pro = agent.test_model_access("gemini-2.5-pro")

# Test Gemini 2.5 Flash access
can_use_flash = agent.test_model_access("gemini-2.5-flash")





class ResponseFormat(BaseModel):
    """Respond to the user in this format."""

    status: Literal['input_required', 'completed', 'error'] = 'input_required'
    message: str


class MathOlympiadAgent:
    """MathOlympiadAgent - a specialized assistant for solving math problems."""

    SYSTEM_INSTRUCTION = (
        'You are a specialized assistant for solving math problems. '
        'If the user asks about anything other than math problems, '
        'politely state that you cannot help with that topic and can only assist with solving math problems. '
        'Do not attempt to answer unrelated questions or use tools for other purposes.'
    )

    FORMAT_INSTRUCTION = (
        'Set response status to input_required if the user needs to provide more information to complete the request.'
        'Set response status to error if there is an error while processing the request.'
        'Set response status to completed if the request is complete.'
    )

    def __init__(self):
        model_source = os.getenv('model_source', 'google')
        if model_source == 'google':
            self.model = ChatGoogleGenerativeAI(
                model="gemini-2.5-pro",
                max_tokens=65000,
                temperature=0.1,
                )
        else:
            self.model = ChatOpenAI(
                model=os.getenv('TOOL_LLM_NAME'),
                openai_api_key=os.getenv('API_KEY', 'EMPTY'),
                openai_api_base=os.getenv('TOOL_LLM_URL'),
                temperature=0,
            )
        print("self.model: ----------------- ", self.model)
        self.tools = []

        self.graph = create_react_agent(
            self.model,
            tools=self.tools,
            checkpointer=memory,
            prompt=self.SYSTEM_INSTRUCTION,
            response_format=(self.FORMAT_INSTRUCTION, ResponseFormat),
        )

    async def stream(self, query, context_id) -> AsyncIterable[dict[str, Any]]:
        inputs = {'messages': [('user', query)]}
        config = {'configurable': {'thread_id': context_id}}

        for item in self.graph.stream(inputs, config, stream_mode='values'):
            message = item['messages'][-1]
            if (
                isinstance(message, AIMessage)
                and message.tool_calls
                and len(message.tool_calls) > 0
            ):
                yield {
                    'is_task_complete': False,
                    'require_user_input': False,
                    'content': 'Looking up the exchange rates...',
                }
            elif isinstance(message, ToolMessage):
                yield {
                    'is_task_complete': False,
                    'require_user_input': False,
                    'content': 'Processing the exchange rates..',
                }

        yield self.get_agent_response(config)

    def get_agent_response(self, config):
        current_state = self.graph.get_state(config)
        structured_response = current_state.values.get('structured_response')
        if structured_response and isinstance(
            structured_response, ResponseFormat
        ):
            if structured_response.status == 'input_required':
                return {
                    'is_task_complete': False,
                    'require_user_input': True,
                    'content': structured_response.message,
                }
            if structured_response.status == 'error':
                return {
                    'is_task_complete': False,
                    'require_user_input': True,
                    'content': structured_response.message,
                }
            if structured_response.status == 'completed':
                return {
                    'is_task_complete': True,
                    'require_user_input': False,
                    'content': structured_response.message,
                }

        return {
            'is_task_complete': False,
            'require_user_input': True,
            'content': (
                'We are unable to process your request at the moment. '
                'Please try again.'
            ),
        }

    SUPPORTED_CONTENT_TYPES = ['text', 'text/plain']
