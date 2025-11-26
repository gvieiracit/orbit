"""
Base class for all Orbit tools.
"""

from abc import ABC, abstractmethod
from typing import Any, Dict, Optional
import logging

from ..config.ontology_config import OntologyConfig
from ..config.graph_config import GraphConfig


logger = logging.getLogger(__name__)


class OrbitTool(ABC):
    """
    Abstract base class for all modernisation program-specific tools.
    
    Tools are the interface between the LLM agent and the graph database.
    Each tool must implement the execute method and provide a specification
    for the LLM to understand how to use it.
    """
    
    def __init__(
        self,
        modernisation_program_id: str,
        graph_config: GraphConfig,
        ontology: OntologyConfig,
        tool_config: Optional[Dict[str, Any]] = None
    ):
        """
        Initialize the tool.
        
        Args:
            modernisation_program_id: Modernisation program identifier (e.g., 'microstrategy')
            graph_config: Graph database configuration
            ontology: Modernisation program ontology
            tool_config: Additional tool-specific configuration
        """
        self.modernisation_program_id = modernisation_program_id
        self.graph_config = graph_config
        self.ontology = ontology
        self.tool_config = tool_config or {}
        self.logger = logging.getLogger(f"{__name__}.{self.__class__.__name__}")
    
    @abstractmethod
    def execute(self, **kwargs) -> Dict[str, Any]:
        """
        Execute the tool with given parameters.
        
        Args:
            **kwargs: Tool-specific parameters
            
        Returns:
            Tool execution result as dictionary
            
        Raises:
            ToolExecutionError: If execution fails
        """
        pass
    
    @abstractmethod
    def get_specification(self) -> Dict[str, Any]:
        """
        Get the tool specification for LLM function calling.
        
        Returns:
            Tool specification in OpenAI function calling format
        """
        pass
    
    def validate_input(self, **kwargs) -> tuple[bool, Optional[str]]:
        """
        Validate input parameters.
        
        Args:
            **kwargs: Tool parameters
            
        Returns:
            Tuple of (is_valid, error_message)
        """
        # Default implementation - can be overridden
        return True, None
    
    def _log_execution(self, action: str, **details):
        """
        Log tool execution for debugging and tracing.
        
        Args:
            action: Action being performed
            **details: Additional details to log
        """
        self.logger.info(
            f"Tool execution: {self.__class__.__name__}",
            extra={
                "modernisation_program_id": self.modernisation_program_id,
                "action": action,
                **details
            }
        )


class ToolExecutionError(Exception):
    """Raised when tool execution fails."""
    
    def __init__(self, message: str, tool_name: str, details: Optional[Dict[str, Any]] = None):
        """
        Initialize the error.
        
        Args:
            message: Error message
            tool_name: Name of the tool that failed
            details: Additional error details
        """
        super().__init__(message)
        self.tool_name = tool_name
        self.details = details or {}

