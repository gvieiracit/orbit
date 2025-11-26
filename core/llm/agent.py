"""
ReAct agent implementation using LangChain.
"""

import asyncio
import logging
from typing import Any, Dict, List, Optional, Callable

from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_core.language_models import BaseChatModel
from langchain_core.tools import BaseTool
from langchain_core.messages import AIMessage, ToolMessage
from langgraph.prebuilt import create_react_agent


logger = logging.getLogger(__name__)


class ReActAgent:
    """
    ReAct (Reasoning + Acting) agent for LLM-powered tool use.
    
    The agent:
    1. Reasons about what needs to be done
    2. Acts by invoking tools
    3. Observes the results
    4. Continues until the task is complete
    """
    
    def __init__(
        self,
        llm: BaseChatModel,
        tools: List[BaseTool],
        system_prompt: str,
        max_iterations: int = 10,
        verbose: bool = False,
        on_tool_start: Optional[Callable] = None,
        on_tool_end: Optional[Callable] = None,
        on_tool_error: Optional[Callable] = None,
        on_reasoning_complete: Optional[Callable] = None
    ):
        """
        Initialize the ReAct agent.
        
        Args:
            llm: LangChain chat model
            tools: List of available tools
            system_prompt: System instructions
            max_iterations: Maximum reasoning iterations
            verbose: Whether to log detailed execution
            on_tool_start: Callback when tool execution starts
            on_tool_end: Callback when tool execution ends
            on_tool_error: Callback when tool execution encounters errors
            on_reasoning_complete: Callback when agent completes reasoning phase
        """
        self.llm = llm
        self.tools = tools
        self.system_prompt = system_prompt
        self.max_iterations = max_iterations
        self.verbose = verbose
        self.on_tool_start = on_tool_start
        self.on_tool_end = on_tool_end
        self.on_tool_error = on_tool_error
        self.on_reasoning_complete = on_reasoning_complete
        
        # Create the agent
        self.agent_executor = self._create_agent()
    
    def _create_agent(self):
        """
        Create the LangGraph agent.
        
        Returns:
            Agent instance
        """
        # Create the agent using LangGraph's prebuilt react agent
        # The system prompt is passed as the 'prompt' parameter
        agent = create_react_agent(
            model=self.llm,
            tools=self.tools,
            prompt=self.system_prompt  # System message for the agent
        )
        
        return agent
    
    def run(
        self,
        input_text: str,
        chat_history: Optional[List] = None
    ) -> Dict[str, Any]:
        """
        Run the agent on input text.
        
        Args:
            input_text: User input
            chat_history: Optional conversation history
            
        Returns:
            Dictionary with output and intermediate steps
        """
        try:
            # Prepare messages
            messages = chat_history or []
            messages.append({"role": "user", "content": input_text})
            
            # Stream the execution to show progress
            step_count = 0
            tool_calls = []
            tool_errors = {}  # Track errors per tool call
            reasoning_shown = False
            
            for chunk in self.agent_executor.stream({
                "messages": messages
            }):
                # Process each chunk
                if "agent" in chunk:
                    agent_output = chunk["agent"]
                    messages_in_chunk = agent_output.get("messages", [])
                    
                    for msg in messages_in_chunk:
                        # Capture reasoning output before tool calls
                        if isinstance(msg, AIMessage) and not msg.tool_calls and msg.content and not reasoning_shown:
                            if self.on_reasoning_complete:
                                self.on_reasoning_complete(msg.content)
                                reasoning_shown = True
                        
                        if isinstance(msg, AIMessage) and msg.tool_calls:
                            # Tool is about to be called
                            for tool_call in msg.tool_calls:
                                step_count += 1
                                tool_name = tool_call.get("name", "unknown")
                                tool_input = tool_call.get("args", {})
                                tool_calls.append({"tool": tool_name, "input": tool_input, "step": step_count})
                                
                                if self.on_tool_start:
                                    self.on_tool_start(tool_name, tool_input, step_count)
                
                elif "tools" in chunk:
                    # Tool execution completed
                    tools_output = chunk["tools"]
                    messages_in_chunk = tools_output.get("messages", [])
                    
                    for msg in messages_in_chunk:
                        if isinstance(msg, ToolMessage):
                            # Check if the message contains error information
                            content_str = str(msg.content)
                            if "error" in content_str.lower() or "failed" in content_str.lower():
                                # Track this as a potential error
                                if msg.name not in tool_errors:
                                    tool_errors[msg.name] = []
                                tool_errors[msg.name].append(content_str)
                            
                            if self.on_tool_end:
                                self.on_tool_end(msg.name, msg.content)
            
            # Get final result
            result = self.agent_executor.invoke({
                "messages": messages
            })
            
            # Extract the response
            output_messages = result.get("messages", [])
            output = output_messages[-1].content if output_messages else ""
            
            # Check if we had errors but still succeeded
            if tool_errors and self.on_tool_error:
                for tool_name, errors in tool_errors.items():
                    self.on_tool_error(tool_name, errors)
            
            return {
                "success": True,
                "output": output,
                "intermediate_steps": tool_calls,
                "iterations": step_count,
                "had_errors": bool(tool_errors)
            }
        except Exception as e:
            logger.error(f"Agent execution failed: {e}")
            return {
                "success": False,
                "error": str(e),
                "output": "",
                "intermediate_steps": []
            }
    
    async def arun(
        self,
        input_text: str,
        chat_history: Optional[List] = None
    ) -> Dict[str, Any]:
        """
        Run the agent asynchronously with streaming support.
        
        Args:
            input_text: User input
            chat_history: Optional conversation history
            
        Returns:
            Dictionary with output and intermediate steps
        """
        try:
            # Prepare messages
            messages = chat_history or []
            messages.append({"role": "user", "content": input_text})
            
            # Stream the execution to show progress
            step_count = 0
            tool_calls = []
            tool_errors = {}
            reasoning_shown = False
            
            async for chunk in self.agent_executor.astream({
                "messages": messages
            }):
                # Process each chunk
                if "agent" in chunk:
                    agent_output = chunk["agent"]
                    messages_in_chunk = agent_output.get("messages", [])
                    
                    for msg in messages_in_chunk:
                        # Capture reasoning output before tool calls
                        if isinstance(msg, AIMessage) and not msg.tool_calls and msg.content and not reasoning_shown:
                            if self.on_reasoning_complete:
                                # Call async callback
                                if asyncio.iscoroutinefunction(self.on_reasoning_complete):
                                    await self.on_reasoning_complete(msg.content)
                                else:
                                    self.on_reasoning_complete(msg.content)
                                reasoning_shown = True
                        
                        if isinstance(msg, AIMessage) and msg.tool_calls:
                            # Tool is about to be called
                            for tool_call in msg.tool_calls:
                                step_count += 1
                                tool_name = tool_call.get("name", "unknown")
                                tool_input = tool_call.get("args", {})
                                tool_calls.append({"tool": tool_name, "input": tool_input, "step": step_count})
                                
                                if self.on_tool_start:
                                    # Call async callback
                                    if asyncio.iscoroutinefunction(self.on_tool_start):
                                        await self.on_tool_start(tool_name, tool_input, step_count)
                                    else:
                                        self.on_tool_start(tool_name, tool_input, step_count)
                
                elif "tools" in chunk:
                    # Tool execution completed
                    tools_output = chunk["tools"]
                    messages_in_chunk = tools_output.get("messages", [])
                    
                    for msg in messages_in_chunk:
                        if isinstance(msg, ToolMessage):
                            # Check if the message contains error information
                            content_str = str(msg.content)
                            if "error" in content_str.lower() or "failed" in content_str.lower():
                                # Track this as a potential error
                                if msg.name not in tool_errors:
                                    tool_errors[msg.name] = []
                                tool_errors[msg.name].append(content_str)
                            
                            if self.on_tool_end:
                                # Call async callback
                                if asyncio.iscoroutinefunction(self.on_tool_end):
                                    await self.on_tool_end(msg.name, msg.content)
                                else:
                                    self.on_tool_end(msg.name, msg.content)
            
            # Get final result
            result = await self.agent_executor.ainvoke({
                "messages": messages
            })
            
            # Extract the response
            output_messages = result.get("messages", [])
            output = output_messages[-1].content if output_messages else ""
            
            # Check if we had errors but still succeeded
            if tool_errors and self.on_tool_error:
                for tool_name, errors in tool_errors.items():
                    # Call async callback
                    if asyncio.iscoroutinefunction(self.on_tool_error):
                        await self.on_tool_error(tool_name, errors)
                    else:
                        self.on_tool_error(tool_name, errors)
            
            return {
                "success": True,
                "output": output,
                "intermediate_steps": tool_calls,
                "iterations": step_count,
                "had_errors": bool(tool_errors)
            }
        except Exception as e:
            logger.error(f"Agent execution failed: {e}")
            return {
                "success": False,
                "error": str(e),
                "output": "",
                "intermediate_steps": []
            }

