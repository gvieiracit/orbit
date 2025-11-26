"""
GraphRetrievalTool: Query the graph for nodes, relationships, and paths.
"""

from typing import Any, Dict, List, Optional

from core.tools.base import OrbitTool, ToolExecutionError
from core.graph.client import GraphClient
from core.graph.operations import GraphOperations
from core.config.loader import ConfigLoader


class GraphRetrievalTool(OrbitTool):
    """
    Query the MicroStrategy graph for information.
    
    This tool:
    - Finds nodes by properties
    - Finds relationships between nodes
    - Executes custom Cypher queries
    - Returns structured results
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
            "name": "graph_retrieval",
            "description": (
                "Query the MicroStrategy graph to find nodes, relationships, and patterns. "
                "Use this to answer questions about what exists in the graph."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "query_type": {
                        "type": "string",
                        "enum": ["find_nodes", "find_relationships", "cypher_query"],
                        "description": "Type of query to execute"
                    },
                    "node_label": {
                        "type": "string",
                        "description": "Node label to search for (for find_nodes)"
                    },
                    "properties": {
                        "type": "object",
                        "description": "Properties to match (optional)"
                    },
                    "from_label": {
                        "type": "string",
                        "description": "Source node label (for find_relationships)"
                    },
                    "to_label": {
                        "type": "string",
                        "description": "Target node label (for find_relationships)"
                    },
                    "relationship_type": {
                        "type": "string",
                        "description": "Relationship type (for find_relationships)"
                    },
                    "cypher": {
                        "type": "string",
                        "description": "Cypher query string (for cypher_query)"
                    },
                    "parameters": {
                        "type": "object",
                        "description": "Query parameters (for cypher_query)"
                    },
                    "limit": {
                        "type": "integer",
                        "description": "Maximum number of results to return"
                    }
                },
                "required": ["query_type"]
            }
        }
    
    def execute(self, **kwargs) -> Dict[str, Any]:
        """
        Execute a graph retrieval query.
        
        Args:
            query_type: Type of query (find_nodes, find_relationships, cypher_query)
            **kwargs: Query-specific parameters
            
        Returns:
            Dictionary with query results
        """
        query_type = kwargs.get("query_type")
        
        try:
            if query_type == "find_nodes":
                return self._find_nodes(kwargs)
            elif query_type == "find_relationships":
                return self._find_relationships(kwargs)
            elif query_type == "cypher_query":
                return self._execute_cypher(kwargs)
            else:
                raise ToolExecutionError(
                    f"Unknown query type: {query_type}",
                    "graph_retrieval"
                )
        except Exception as e:
            return {
                "success": False,
                "error": str(e)
            }
    
    def _find_nodes(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """Find nodes by label and properties."""
        label = params.get("node_label")
        properties = params.get("properties")
        limit = params.get("limit")
        
        if not label:
            raise ToolExecutionError("node_label is required", "graph_retrieval")
        
        nodes = self.graph_ops.find_nodes(label, properties, limit)
        
        return {
            "success": True,
            "query_type": "find_nodes",
            "node_label": label,
            "count": len(nodes),
            "nodes": nodes
        }
    
    def _find_relationships(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """Find relationships between nodes."""
        from_label = params.get("from_label")
        to_label = params.get("to_label")
        rel_type = params.get("relationship_type")
        properties = params.get("properties")
        limit = params.get("limit")
        
        relationships = self.graph_ops.find_relationships(
            from_label, to_label, rel_type, properties, limit
        )
        
        return {
            "success": True,
            "query_type": "find_relationships",
            "count": len(relationships),
            "relationships": relationships
        }
    
    def _execute_cypher(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """Execute a custom Cypher query."""
        cypher = params.get("cypher")
        query_params = params.get("parameters", {})
        
        if not cypher:
            raise ToolExecutionError("cypher query is required", "graph_retrieval")
        
        # Execute query (read-only)
        results = self.graph_client.execute_read_transaction(cypher, query_params)
        
        return {
            "success": True,
            "query_type": "cypher_query",
            "count": len(results),
            "results": results
        }

