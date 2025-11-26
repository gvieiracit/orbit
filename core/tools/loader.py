"""
Dynamic tool loading from entrypoint strings.
"""

import importlib
import logging
from typing import Type, Any

from .base import OrbitTool


logger = logging.getLogger(__name__)


class ToolLoadError(Exception):
    """Raised when tool loading fails."""
    pass


class ToolLoader:
    """
    Dynamically loads tool classes from Python module paths.
    """
    
    @staticmethod
    def load_tool_class(entrypoint: str) -> Type[OrbitTool]:
        """
        Load a tool class from an entrypoint string.
        
        Entrypoint format: "module.path:ClassName"
        Example: "modernisation_programs.microstrategy.tools.graph_processor:GraphProcessorTool"
        
        Args:
            entrypoint: Python module path and class name
            
        Returns:
            Tool class (not instantiated)
            
        Raises:
            ToolLoadError: If loading fails
        """
        try:
            # Split module path and class name
            if ":" not in entrypoint:
                raise ToolLoadError(
                    f"Invalid entrypoint format: {entrypoint}. "
                    f"Expected 'module.path:ClassName'"
                )
            
            module_path, class_name = entrypoint.split(":", 1)
            
            # Import the module
            module = importlib.import_module(module_path)
            
            # Get the class
            if not hasattr(module, class_name):
                raise ToolLoadError(
                    f"Class '{class_name}' not found in module '{module_path}'"
                )
            
            tool_class = getattr(module, class_name)
            
            # Verify it's a subclass of OrbitTool
            if not isinstance(tool_class, type) or not issubclass(tool_class, OrbitTool):
                raise ToolLoadError(
                    f"Class '{class_name}' is not a subclass of OrbitTool"
                )
            
            logger.debug(f"Successfully loaded tool class: {entrypoint}")
            return tool_class
            
        except ImportError as e:
            raise ToolLoadError(f"Failed to import module '{module_path}': {e}")
        except Exception as e:
            raise ToolLoadError(f"Failed to load tool from '{entrypoint}': {e}")
    
    @staticmethod
    def instantiate_tool(
        tool_class: Type[OrbitTool],
        modernisation_program_id: str,
        graph_config: Any,
        ontology: Any,
        tool_config: Any = None
    ) -> OrbitTool:
        """
        Instantiate a tool class.
        
        Args:
            tool_class: Tool class to instantiate
            modernisation_program_id: Modernisation program identifier
            graph_config: Graph configuration
            ontology: Ontology configuration
            tool_config: Additional tool configuration
            
        Returns:
            Instantiated tool
            
        Raises:
            ToolLoadError: If instantiation fails
        """
        try:
            tool = tool_class(
                modernisation_program_id=modernisation_program_id,
                graph_config=graph_config,
                ontology=ontology,
                tool_config=tool_config
            )
            logger.debug(
                f"Successfully instantiated tool: {tool_class.__name__} "
                f"for modernisation program '{modernisation_program_id}'"
            )
            return tool
        except Exception as e:
            raise ToolLoadError(
                f"Failed to instantiate tool '{tool_class.__name__}': {e}"
            )

