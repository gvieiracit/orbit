"""
Query handler orchestration for chat interactions.
"""

import logging
from typing import Dict, Any, Optional, List, Callable

from .client import LLMClient
from .agent import ReActAgent
from .prompts import PromptManager
from .conversation import ConversationManager
from ..tools.registry import ToolRegistry


logger = logging.getLogger(__name__)


class QueryHandler:
    """
    Orchestrates query operations for the Orbit system.
    
    This handler manages LLM-driven interactions with the graph database.
    """
    
    def __init__(
        self,
        llm_client: LLMClient,
        tool_registry: ToolRegistry,
        prompt_manager: PromptManager,
        conversation_manager: Optional[ConversationManager] = None
    ):
        """
        Initialize query handler.
        
        Args:
            llm_client: LLM client
            tool_registry: Tool registry
            prompt_manager: Prompt manager
            conversation_manager: Optional conversation manager for multi-turn
        """
        self.llm_client = llm_client
        self.tool_registry = tool_registry
        self.prompt_manager = prompt_manager
        self.conversation_manager = conversation_manager or ConversationManager()
    
    def ask(
        self,
        question: str,
        modernisation_program_id: str,
        conversation_id: Optional[str] = None,
        context: Optional[Dict[str, Any]] = None,
        on_tool_start: Optional[Callable] = None,
        on_tool_end: Optional[Callable] = None,
        on_tool_error: Optional[Callable] = None,
        on_reasoning_complete: Optional[Callable] = None
    ) -> Dict[str, Any]:
        """
        Answer a question using the graph (used internally by chat commands).
        
        Args:
            question: Natural language question
            modernisation_program_id: Modernisation program identifier (e.g., 'microstrategy')
            conversation_id: Optional conversation ID for multi-turn
            context: Optional additional context
            
        Returns:
            Dictionary with answer and supporting information
        """
        logger.info(f"Answering question for modernisation program: {modernisation_program_id}")
        
        try:
            # Load modernisation program-specific prompt
            system_prompt = self.prompt_manager.load_ask_prompt(modernisation_program_id)
            
            # Get all query tools for this modernisation program
            tools = self.tool_registry.get_langchain_tools(modernisation_program_id)
            
            if not tools:
                return {
                    "success": False,
                    "error": f"No tools found for system '{modernisation_program_id}'"
                }
            
            # Get conversation history if provided
            chat_history = []
            if conversation_id:
                chat_history = self.conversation_manager.get_history(
                    conversation_id,
                    as_langchain_messages=True
                )
            
            # Create agent with chat prompt and all tools
            agent = ReActAgent(
                llm=self.llm_client.client,
                tools=tools,
                system_prompt=system_prompt,
                max_iterations=15,
                verbose=True,
                on_tool_start=on_tool_start,
                on_tool_end=on_tool_end,
                on_tool_error=on_tool_error,
                on_reasoning_complete=on_reasoning_complete
            )
            
            # Prepare input
            input_text = self._prepare_input(question, context)
            
            # Run agent
            result = agent.run(input_text, chat_history)
            
            # Store in conversation history if conversation_id provided
            if conversation_id:
                self.conversation_manager.add_message(
                    conversation_id,
                    "human",
                    question
                )
                if result["success"]:
                    self.conversation_manager.add_message(
                        conversation_id,
                        "ai",
                        result["output"]
                    )
            
            if result["success"]:
                logger.info(
                    f"Question answered. Iterations: {result['iterations']}"
                )
                return {
                    "success": True,
                    "modernisation_program_id": modernisation_program_id,
                    "question": question,
                    "answer": result["output"],
                    "iterations": result["iterations"],
                    "intermediate_steps": result["intermediate_steps"],
                    "conversation_id": conversation_id
                }
            else:
                logger.error(f"Question answering failed: {result.get('error')}")
                return {
                    "success": False,
                    "error": result.get("error"),
                    "modernisation_program_id": modernisation_program_id,
                    "question": question
                }
                
        except Exception as e:
            logger.error(f"Question answering failed with exception: {e}")
            return {
                "success": False,
                "error": str(e),
                "modernisation_program_id": modernisation_program_id,
                "question": question
            }
    
    async def aask(
        self,
        question: str,
        modernisation_program_id: str,
        conversation_id: Optional[str] = None,
        context: Optional[Dict[str, Any]] = None,
        on_tool_start: Optional[Callable] = None,
        on_tool_end: Optional[Callable] = None,
        on_tool_error: Optional[Callable] = None,
        on_reasoning_complete: Optional[Callable] = None
    ) -> Dict[str, Any]:
        """
        Answer a question asynchronously (used internally by WebSocket chat).
        
        Args:
            question: Natural language question
            modernisation_program_id: Modernisation program identifier
            conversation_id: Optional conversation ID for multi-turn
            context: Optional additional context
            on_tool_start: Optional callback when tool execution starts
            on_tool_end: Optional callback when tool execution ends
            on_tool_error: Optional callback when tool encounters error
            on_reasoning_complete: Optional callback when reasoning is complete
            
        Returns:
            Dictionary with answer and supporting information
        """
        logger.info(f"Answering question asynchronously for modernisation program: {modernisation_program_id}")
        
        try:
            # Load modernisation program-specific prompt
            system_prompt = self.prompt_manager.load_ask_prompt(modernisation_program_id)
            
            # Get all query tools for this modernisation program
            tools = self.tool_registry.get_langchain_tools(modernisation_program_id)
            
            if not tools:
                return {
                    "success": False,
                    "error": f"No tools found for system '{modernisation_program_id}'"
                }
            
            # Get conversation history if provided
            chat_history = []
            if conversation_id:
                chat_history = self.conversation_manager.get_history(
                    conversation_id,
                    as_langchain_messages=True
                )
            
            # Create agent with callbacks
            agent = ReActAgent(
                llm=self.llm_client.client,
                tools=tools,
                system_prompt=system_prompt,
                max_iterations=15,
                verbose=True,
                on_tool_start=on_tool_start,
                on_tool_end=on_tool_end,
                on_tool_error=on_tool_error,
                on_reasoning_complete=on_reasoning_complete
            )
            
            # Prepare input
            input_text = self._prepare_input(question, context)
            
            # Run agent asynchronously
            result = await agent.arun(input_text, chat_history)
            
            # Store in conversation history if conversation_id provided
            if conversation_id:
                self.conversation_manager.add_message(
                    conversation_id,
                    "human",
                    question
                )
                if result["success"]:
                    self.conversation_manager.add_message(
                        conversation_id,
                        "ai",
                        result["output"]
                    )
            
            if result["success"]:
                logger.info(
                    f"Question answered async. Iterations: {result['iterations']}"
                )
                return {
                    "success": True,
                    "modernisation_program_id": modernisation_program_id,
                    "question": question,
                    "answer": result["output"],
                    "iterations": result["iterations"],
                    "intermediate_steps": result["intermediate_steps"],
                    "conversation_id": conversation_id
                }
            else:
                logger.error(f"Async question answering failed: {result.get('error')}")
                return {
                    "success": False,
                    "error": result.get("error"),
                    "modernisation_program_id": modernisation_program_id,
                    "question": question
                }
                
        except Exception as e:
            logger.error(f"Async question answering failed with exception: {e}")
            return {
                "success": False,
                "error": str(e),
                "modernisation_program_id": modernisation_program_id,
                "question": question
            }
    
    def _prepare_input(
        self,
        question: str,
        context: Optional[Dict[str, Any]] = None
    ) -> str:
        """
        Prepare input question for the agent.
        
        Args:
            question: Question text
            context: Optional context
            
        Returns:
            Formatted input string
        """
        if context:
            context_str = "\n".join([f"{k}: {v}" for k, v in context.items()])
            return f"Context:\n{context_str}\n\nQuestion:\n{question}"
        else:
            return question

