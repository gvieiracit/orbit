"""
GraphProcessorTool: Processes text/metadata into graph operations.
"""

from typing import Any, Dict, List
from datetime import datetime

from core.tools.base import OrbitTool, ToolExecutionError
from core.graph.client import GraphClient
from core.graph.operations import GraphOperations
from core.config.loader import ConfigLoader


class GraphProcessorTool(OrbitTool):
    """
    Processes incoming text and metadata into structured graph operations.
    
    This tool:
    - Extracts entities from text
    - Deduplicates nodes
    - Creates/updates graph nodes and relationships
    - Returns details about what changed
    """
    
    def __init__(self, modernisation_program_id: str, graph_config, ontology, tool_config=None):
        super().__init__(modernisation_program_id, graph_config, ontology, tool_config)
        
        # Initialize graph client and operations
        config_loader = ConfigLoader()
        self.graph_client = GraphClient(graph_config, config_loader)
        self.graph_client.connect()
        self.graph_ops = GraphOperations(self.graph_client, ontology)
    
    def get_specification(self) -> Dict[str, Any]:
        """Get tool specification for LLM."""
        return {
            "name": "graph_processor",
            "description": (
                "Process text and metadata into graph operations. "
                "Use this to create or update nodes and relationships in the graph. "
                "The tool handles deduplication automatically."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "operations": {
                        "type": "array",
                        "description": "List of graph operations to execute",
                        "items": {
                            "type": "object",
                            "properties": {
                                "operation_type": {
                                    "type": "string",
                                    "enum": ["create_node", "update_node", "merge_node", "create_relationship"],
                                    "description": "Type of operation"
                                },
                                "node_label": {
                                    "type": "string",
                                    "description": "Node label (for node operations)"
                                },
                                "properties": {
                                    "type": "object",
                                    "description": "Node properties"
                                },
                                "match_properties": {
                                    "type": "object",
                                    "description": "Properties to match for merge/update operations"
                                },
                                "from_label": {
                                    "type": "string",
                                    "description": "Source node label (for relationships)"
                                },
                                "from_properties": {
                                    "type": "object",
                                    "description": "Source node properties (for relationships)"
                                },
                                "to_label": {
                                    "type": "string",
                                    "description": "Target node label (for relationships)"
                                },
                                "to_properties": {
                                    "type": "object",
                                    "description": "Target node properties (for relationships)"
                                },
                                "relationship_type": {
                                    "type": "string",
                                    "description": "Relationship type (for relationships)"
                                },
                                "relationship_properties": {
                                    "type": "object",
                                    "description": "Relationship properties (optional)"
                                }
                            },
                            "required": ["operation_type"]
                        }
                    }
                },
                "required": ["operations"]
            }
        }
    
    def execute(self, **kwargs) -> Dict[str, Any]:
        """
        Execute graph processing operations.
        
        Args:
            operations: List of operation dictionaries
            
        Returns:
            Dictionary with execution results
        """
        operations = kwargs.get("operations", [])
        
        if not operations:
            return {
                "success": False,
                "error": "No operations provided"
            }
        
        results = []
        errors = []
        
        for i, operation in enumerate(operations):
            try:
                result = self._execute_operation(operation)
                results.append({
                    "operation_index": i,
                    "success": True,
                    "result": result
                })
            except Exception as e:
                errors.append({
                    "operation_index": i,
                    "error": str(e),
                    "operation": operation
                })
        
        return {
            "success": len(errors) == 0,
            "operations_executed": len(results),
            "operations_failed": len(errors),
            "results": results,
            "errors": errors
        }
    
    def _execute_operation(self, operation: Dict[str, Any]) -> Dict[str, Any]:
        """
        Execute a single graph operation.
        
        Args:
            operation: Operation specification
            
        Returns:
            Operation result
        """
        op_type = operation.get("operation_type")
        
        if op_type == "create_node":
            return self._create_node(operation)
        elif op_type == "update_node":
            return self._update_node(operation)
        elif op_type == "merge_node":
            return self._merge_node(operation)
        elif op_type == "create_relationship":
            return self._create_relationship(operation)
        else:
            raise ToolExecutionError(
                f"Unknown operation type: {op_type}",
                "graph_processor"
            )
    
    def _create_node(self, operation: Dict[str, Any]) -> Dict[str, Any]:
        """Create a new node."""
        label = operation.get("node_label")
        properties = operation.get("properties", {})
        
        if not label:
            raise ToolExecutionError("node_label is required", "graph_processor")
        
        node = self.graph_ops.create_node(label, properties)
        
        return {
            "operation": "create_node",
            "node_label": label,
            "node": node
        }
    
    def _update_node(self, operation: Dict[str, Any]) -> Dict[str, Any]:
        """Update an existing node."""
        label = operation.get("node_label")
        match_properties = operation.get("match_properties", {})
        properties = operation.get("properties", {})
        
        if not label or not match_properties:
            raise ToolExecutionError(
                "node_label and match_properties are required",
                "graph_processor"
            )
        
        node = self.graph_ops.update_node(label, match_properties, properties)
        
        return {
            "operation": "update_node",
            "node_label": label,
            "matched": node is not None,
            "node": node
        }
    
    def _merge_node(self, operation: Dict[str, Any]) -> Dict[str, Any]:
        """Merge (create or update) a node."""
        label = operation.get("node_label")
        match_properties = operation.get("match_properties", {})
        properties = operation.get("properties", {})
        
        if not label or not match_properties:
            raise ToolExecutionError(
                "node_label and match_properties are required",
                "graph_processor"
            )
        
        node, was_created = self.graph_ops.merge_node(
            label, match_properties, properties
        )
        
        return {
            "operation": "merge_node",
            "node_label": label,
            "was_created": was_created,
            "node": node
        }
    
    def _create_relationship(self, operation: Dict[str, Any]) -> Dict[str, Any]:
        """Create a relationship between two nodes."""
        from_label = operation.get("from_label")
        from_properties = operation.get("from_properties", {})
        to_label = operation.get("to_label")
        to_properties = operation.get("to_properties", {})
        rel_type = operation.get("relationship_type")
        rel_properties = operation.get("relationship_properties")
        
        if not all([from_label, from_properties, to_label, to_properties, rel_type]):
            raise ToolExecutionError(
                "from_label, from_properties, to_label, to_properties, "
                "and relationship_type are required",
                "graph_processor"
            )
        
        result = self.graph_ops.create_relationship(
            from_label, from_properties,
            to_label, to_properties,
            rel_type, rel_properties
        )
        
        return {
            "operation": "create_relationship",
            "relationship_type": rel_type,
            "from_node": result["from_node"],
            "to_node": result["to_node"],
            "relationship": result["relationship"]
        }

