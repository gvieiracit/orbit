"""
Convert Orbit tools to LangChain tool specifications.
"""

import logging
from typing import List, Dict, Any
from langchain_core.tools import StructuredTool
from pydantic import BaseModel, create_model

from .base import OrbitTool


logger = logging.getLogger(__name__)


class ToolSpecificationError(Exception):
    """Raised when tool specification conversion fails."""
    pass


class ToolSpecificationConverter:
    """
    Converts Orbit tools to LangChain tool format.
    """
    
    @staticmethod
    def to_langchain_tool(orbit_tool: OrbitTool, exposed_name: str) -> StructuredTool:
        """
        Convert an OrbitTool to a LangChain StructuredTool.
        
        Args:
            orbit_tool: Orbit tool instance
            exposed_name: Name to expose to the LLM
            
        Returns:
            LangChain StructuredTool
            
        Raises:
            ToolSpecificationError: If conversion fails
        """
        try:
            # Get the tool specification
            spec = orbit_tool.get_specification()
            
            # Extract components
            description = spec.get("description", "")
            parameters = spec.get("parameters", {})
            
            # Create a dynamic Pydantic model for the parameters
            args_schema = ToolSpecificationConverter._create_args_schema(
                exposed_name,
                parameters
            )
            
            # Create the LangChain tool
            def tool_func(**kwargs):
                """Wrapper function that calls the Orbit tool's execute method."""
                try:
                    return orbit_tool.execute(**kwargs)
                except Exception as e:
                    logger.error(f"Tool execution failed: {e}")
                    return {
                        "error": str(e),
                        "success": False
                    }
            
            langchain_tool = StructuredTool(
                name=exposed_name,
                description=description,
                func=tool_func,
                args_schema=args_schema
            )
            
            return langchain_tool
            
        except Exception as e:
            raise ToolSpecificationError(
                f"Failed to convert tool to LangChain format: {e}"
            )
    
    @staticmethod
    def _create_args_schema(tool_name: str, parameters: Dict[str, Any]) -> type[BaseModel]:
        """
        Create a Pydantic model from parameter specifications.
        
        Args:
            tool_name: Tool name (used for model name)
            parameters: Parameter specifications
            
        Returns:
            Pydantic model class
        """
        # Extract properties and required fields
        properties = parameters.get("properties", {})
        required_fields = parameters.get("required", [])
        
        # Build field definitions for Pydantic model
        field_definitions = {}
        
        for field_name, field_spec in properties.items():
            field_type = ToolSpecificationConverter._get_python_type(field_spec)
            field_description = field_spec.get("description", "")
            
            # Determine if field is required
            is_required = field_name in required_fields
            
            if is_required:
                field_definitions[field_name] = (
                    field_type,
                    ... if field_description == "" else field_description
                )
            else:
                field_definitions[field_name] = (
                    field_type | None,
                    None
                )
        
        # Create dynamic model
        model_name = f"{tool_name.title().replace('_', '')}Args"
        return create_model(model_name, **field_definitions)
    
    @staticmethod
    def _get_python_type(field_spec: Dict[str, Any]) -> type:
        """
        Convert JSON schema type to Python type.
        
        Args:
            field_spec: Field specification from tool schema
            
        Returns:
            Python type
        """
        field_type = field_spec.get("type", "string")
        
        type_mapping = {
            "string": str,
            "integer": int,
            "number": float,
            "boolean": bool,
            "array": list,
            "object": dict
        }
        
        python_type = type_mapping.get(field_type, str)
        
        # Handle arrays with item types
        if field_type == "array" and "items" in field_spec:
            items_type = ToolSpecificationConverter._get_python_type(field_spec["items"])
            return List[items_type]  # type: ignore
        
        # Handle objects
        if field_type == "object":
            return Dict[str, Any]  # type: ignore
        
        return python_type

