"""
LineageTool: Explore upstream and downstream lineage.
"""

from typing import Any, Dict, List

from core.tools.base import OrbitTool, ToolExecutionError
from core.graph.client import GraphClient
from core.config.loader import ConfigLoader


class LineageTool(OrbitTool):
    """
    Explore lineage and dependencies for MicroStrategy objects.
    
    This tool:
    - Traces upstream dependencies (what feeds into this?)
    - Traces downstream impacts (what depends on this?)
    - Provides full lineage paths
    """
    
    def __init__(self, modernisation_program_id: str, graph_config, ontology, tool_config=None):
        super().__init__(modernisation_program_id, graph_config, ontology, tool_config)
        
        # Initialize graph client
        config_loader = ConfigLoader()
        self.graph_client = GraphClient(graph_config, config_loader)
        self.graph_client.connect()
    
    def get_specification(self) -> Dict[str, Any]:
        """Get tool specification for LLM."""
        return {
            "name": "lineage_explorer",
            "description": (
                "Explore upstream and downstream lineage for MicroStrategy objects. "
                "Use this to understand dependencies and impact analysis."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "node_label": {
                        "type": "string",
                        "description": "Node label (e.g., Report, Dataset)"
                    },
                    "node_properties": {
                        "type": "object",
                        "description": "Properties to identify the node"
                    },
                    "direction": {
                        "type": "string",
                        "enum": ["upstream", "downstream", "both"],
                        "description": "Lineage direction to explore"
                    },
                    "max_depth": {
                        "type": "integer",
                        "description": "Maximum depth to traverse (default: 5)"
                    }
                },
                "required": ["node_label", "node_properties", "direction"]
            }
        }
    
    def execute(self, **kwargs) -> Dict[str, Any]:
        """
        Execute lineage exploration.
        
        Args:
            node_label: Node label
            node_properties: Properties to identify the node
            direction: Lineage direction (upstream, downstream, both)
            max_depth: Maximum traversal depth
            
        Returns:
            Dictionary with lineage information
        """
        label = kwargs.get("node_label")
        properties = kwargs.get("node_properties", {})
        direction = kwargs.get("direction", "both")
        max_depth = kwargs.get("max_depth", 5)
        
        if not label or not properties:
            return {
                "success": False,
                "error": "node_label and node_properties are required"
            }
        
        try:
            if direction == "upstream":
                lineage = self._get_upstream_lineage(label, properties, max_depth)
            elif direction == "downstream":
                lineage = self._get_downstream_lineage(label, properties, max_depth)
            elif direction == "both":
                upstream = self._get_upstream_lineage(label, properties, max_depth)
                downstream = self._get_downstream_lineage(label, properties, max_depth)
                lineage = {
                    "upstream": upstream,
                    "downstream": downstream
                }
            else:
                raise ToolExecutionError(
                    f"Invalid direction: {direction}",
                    "lineage_explorer"
                )
            
            return {
                "success": True,
                "node_label": label,
                "direction": direction,
                "lineage": lineage
            }
        except Exception as e:
            return {
                "success": False,
                "error": str(e)
            }
    
    def _get_upstream_lineage(
        self,
        label: str,
        properties: Dict[str, Any],
        max_depth: int
    ) -> Dict[str, Any]:
        """Get upstream lineage (dependencies)."""
        # Build WHERE clause
        where_items = [f"n.{key} = $prop_{key}" for key in properties.keys()]
        where_clause = " AND ".join(where_items)
        
        query = f"""
        MATCH path = (n:{label})<-[*1..{max_depth}]-(upstream)
        WHERE {where_clause}
        WITH n, upstream, relationships(path) as rels, length(path) as depth
        RETURN 
            n as source_node,
            upstream,
            labels(upstream) as upstream_labels,
            [r in rels | type(r)] as relationship_types,
            depth
        ORDER BY depth
        """
        
        parameters = {f"prop_{key}": value for key, value in properties.items()}
        
        results = self.graph_client.execute_read_transaction(query, parameters)
        
        return {
            "count": len(results),
            "dependencies": results
        }
    
    def _get_downstream_lineage(
        self,
        label: str,
        properties: Dict[str, Any],
        max_depth: int
    ) -> Dict[str, Any]:
        """Get downstream lineage (impacts)."""
        # Build WHERE clause
        where_items = [f"n.{key} = $prop_{key}" for key in properties.keys()]
        where_clause = " AND ".join(where_items)
        
        query = f"""
        MATCH path = (n:{label})-[*1..{max_depth}]->(downstream)
        WHERE {where_clause}
        WITH n, downstream, relationships(path) as rels, length(path) as depth
        RETURN 
            n as source_node,
            downstream,
            labels(downstream) as downstream_labels,
            [r in rels | type(r)] as relationship_types,
            depth
        ORDER BY depth
        """
        
        parameters = {f"prop_{key}": value for key, value in properties.items()}
        
        results = self.graph_client.execute_read_transaction(query, parameters)
        
        return {
            "count": len(results),
            "impacts": results
        }

