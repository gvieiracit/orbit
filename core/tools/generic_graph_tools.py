"""
Generic graph tools that work for any system.
These tools provide basic graph operations independent of domain-specific logic.
"""

from typing import Any, Dict, List, Optional
import logging

from .base import OrbitTool, ToolExecutionError
from ..graph.client import GraphClient
from ..config.loader import ConfigLoader


logger = logging.getLogger(__name__)


class FindSimilarNodesTool(OrbitTool):
    """
    Find nodes with names similar to a search term.
    Uses fuzzy matching to help users find objects even with typos.
    """
    
    def __init__(self, modernisation_program_id: str, graph_config, ontology, tool_config=None):
        super().__init__(modernisation_program_id, graph_config, ontology, tool_config)
        
        config_loader = ConfigLoader()
        self.graph_client = GraphClient(graph_config, config_loader)
        self.graph_client.connect()
    
    def get_specification(self) -> Dict[str, Any]:
        """Get tool specification for LLM."""
        return {
            "name": "find_similar_nodes",
            "description": (
                "Find nodes with names similar to a search term (fuzzy matching). "
                "Use this when the user provides a partial or misspelled name. "
                "Returns candidate nodes with similarity scores."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "node_label": {
                        "type": "string",
                        "description": "Node label/type (e.g., Report, Dataset, Table)"
                    },
                    "search_term": {
                        "type": "string",
                        "description": "Search term to match against node names"
                    },
                    "limit": {
                        "type": "integer",
                        "description": "Maximum number of results (default: 10)"
                    }
                },
                "required": ["node_label", "search_term"]
            }
        }
    
    def execute(self, **kwargs) -> Dict[str, Any]:
        """Execute similarity search."""
        node_label = kwargs.get("node_label")
        search_term = kwargs.get("search_term")
        limit = kwargs.get("limit", 10)
        
        if not node_label or not search_term:
            return {
                "success": False,
                "error": "node_label and search_term are required"
            }
        
        try:
            # Search using CONTAINS (case-insensitive)
            query = f"""
            MATCH (n:{node_label})
            WHERE toLower(n.name) CONTAINS toLower($search_term)
            RETURN 
                n.id as node_id,
                n.name as name,
                labels(n) as labels
            LIMIT $limit
            """
            
            results = self.graph_client.execute_read_transaction(
                query, 
                {"search_term": search_term, "limit": limit}
            )
            
            return {
                "success": True,
                "node_label": node_label,
                "search_term": search_term,
                "total_found": len(results),
                "candidates": results
            }
            
        except Exception as e:
            logger.error(f"Find similar nodes failed: {e}")
            return {
                "success": False,
                "error": str(e)
            }


class GetNodesWithPropertyTool(OrbitTool):
    """
    Get all nodes that have a specific property (regardless of value).
    """
    
    def __init__(self, modernisation_program_id: str, graph_config, ontology, tool_config=None):
        super().__init__(modernisation_program_id, graph_config, ontology, tool_config)
        
        config_loader = ConfigLoader()
        self.graph_client = GraphClient(graph_config, config_loader)
        self.graph_client.connect()
    
    def get_specification(self) -> Dict[str, Any]:
        """Get tool specification for LLM."""
        return {
            "name": "get_nodes_with_property",
            "description": (
                "Get all nodes that have a specific property present (regardless of value). "
                "Use this to find nodes with certain metadata fields."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "node_label": {
                        "type": "string",
                        "description": "Node label/type (optional, omit to search all nodes)"
                    },
                    "property_name": {
                        "type": "string",
                        "description": "Property name to check for"
                    },
                    "limit": {
                        "type": "integer",
                        "description": "Maximum number of results (default: 100)"
                    }
                },
                "required": ["property_name"]
            }
        }
    
    def execute(self, **kwargs) -> Dict[str, Any]:
        """Execute property existence check."""
        node_label = kwargs.get("node_label")
        property_name = kwargs.get("property_name")
        limit = kwargs.get("limit", 100)
        
        if not property_name:
            return {
                "success": False,
                "error": "property_name is required"
            }
        
        try:
            # Build query
            if node_label:
                match_clause = f"MATCH (n:{node_label})"
            else:
                match_clause = "MATCH (n)"
            
            query = f"""
            {match_clause}
            WHERE n.{property_name} IS NOT NULL
            RETURN 
                n.id as node_id,
                n.name as name,
                labels(n) as labels,
                n.{property_name} as property_value
            LIMIT $limit
            """
            
            results = self.graph_client.execute_read_transaction(
                query, 
                {"limit": limit}
            )
            
            return {
                "success": True,
                "property_name": property_name,
                "node_label": node_label or "any",
                "total_found": len(results),
                "nodes": results
            }
            
        except Exception as e:
            logger.error(f"Get nodes with property failed: {e}")
            return {
                "success": False,
                "error": str(e)
            }


class GetNodesByPropertyTool(OrbitTool):
    """
    Get all nodes that have a specific property with a specific value.
    """
    
    def __init__(self, modernisation_program_id: str, graph_config, ontology, tool_config=None):
        super().__init__(modernisation_program_id, graph_config, ontology, tool_config)
        
        config_loader = ConfigLoader()
        self.graph_client = GraphClient(graph_config, config_loader)
        self.graph_client.connect()
    
    def get_specification(self) -> Dict[str, Any]:
        """Get tool specification for LLM."""
        return {
            "name": "get_nodes_by_property",
            "description": (
                "Get all nodes that have a specific property value. "
                "Use this to filter nodes by any property."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "node_label": {
                        "type": "string",
                        "description": "Node label/type (optional)"
                    },
                    "property_name": {
                        "type": "string",
                        "description": "Property name to filter by"
                    },
                    "value": {
                        "type": "string",
                        "description": "Property value to match"
                    },
                    "limit": {
                        "type": "integer",
                        "description": "Maximum number of results (default: 100)"
                    }
                },
                "required": ["property_name", "value"]
            }
        }
    
    def execute(self, **kwargs) -> Dict[str, Any]:
        """Execute property value search."""
        node_label = kwargs.get("node_label")
        property_name = kwargs.get("property_name")
        value = kwargs.get("value")
        limit = kwargs.get("limit", 100)
        
        if not property_name or value is None:
            return {
                "success": False,
                "error": "property_name and value are required"
            }
        
        try:
            # Build query
            if node_label:
                match_clause = f"MATCH (n:{node_label})"
            else:
                match_clause = "MATCH (n)"
            
            query = f"""
            {match_clause}
            WHERE n.{property_name} = $value
            RETURN 
                n.id as node_id,
                n.name as name,
                labels(n) as labels,
                properties(n) as all_properties
            LIMIT $limit
            """
            
            results = self.graph_client.execute_read_transaction(
                query, 
                {"value": value, "limit": limit}
            )
            
            return {
                "success": True,
                "property_name": property_name,
                "value": value,
                "node_label": node_label or "any",
                "total_found": len(results),
                "nodes": results
            }
            
        except Exception as e:
            logger.error(f"Get nodes by property failed: {e}")
            return {
                "success": False,
                "error": str(e)
            }


class GetConnectedNodesTool(OrbitTool):
    """
    Get all nodes connected to a given node via relationships.
    """
    
    def __init__(self, modernisation_program_id: str, graph_config, ontology, tool_config=None):
        super().__init__(modernisation_program_id, graph_config, ontology, tool_config)
        
        config_loader = ConfigLoader()
        self.graph_client = GraphClient(graph_config, config_loader)
        self.graph_client.connect()
    
    def get_specification(self) -> Dict[str, Any]:
        """Get tool specification for LLM."""
        return {
            "name": "get_connected_nodes",
            "description": (
                "Get all nodes connected to a given node via ANY relationship type. "
                "Returns all connected nodes regardless of relationship type. "
                "Use lineage_explorer or specialized tools for complex queries instead."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "node_id": {
                        "type": "string",
                        "description": "ID of the source node"
                    },
                    "node_label": {
                        "type": "string",
                        "description": "Label of the source node"
                    },
                    "direction": {
                        "type": "string",
                        "enum": ["out", "in", "both"],
                        "description": "Direction of relationships (default: both)"
                    },
                    "limit": {
                        "type": "integer",
                        "description": "Maximum number of results (default: 100)"
                    }
                },
                "required": ["node_id", "node_label"]
            }
        }
    
    def execute(self, **kwargs) -> Dict[str, Any]:
        """Execute connected nodes query."""
        node_id = kwargs.get("node_id")
        node_label = kwargs.get("node_label")
        direction = kwargs.get("direction", "both")
        limit = kwargs.get("limit", 100)
        
        # Ignore relationship_type if passed (prevent errors)
        if "relationship_type" in kwargs:
            logger.warning(
                f"get_connected_nodes: relationship_type parameter is deprecated and ignored. "
                f"Use specialized tools or lineage_explorer instead."
            )
        
        if not node_id or not node_label:
            return {
                "success": False,
                "error": "node_id and node_label are required"
            }
        
        try:
            # Build relationship pattern based on direction (NO TYPE FILTER)
            if direction == "out":
                rel_pattern = "-[r]->(connected)"
            elif direction == "in":
                rel_pattern = "<-[r]-(connected)"
            else:  # both
                rel_pattern = "-[r]-(connected)"
            
            query = f"""
            MATCH (n:{node_label} {{id: $node_id}})
            MATCH (n){rel_pattern}
            RETURN 
                connected.id as node_id,
                connected.name as name,
                labels(connected) as labels,
                type(r) as relationship_type,
                CASE 
                    WHEN startNode(r) = n THEN 'outgoing'
                    ELSE 'incoming'
                END as direction
            LIMIT $limit
            """
            
            results = self.graph_client.execute_read_transaction(
                query, 
                {"node_id": node_id, "limit": limit}
            )
            
            return {
                "success": True,
                "source_node_id": node_id,
                "direction": direction,
                "total_found": len(results),
                "connected_nodes": results
            }
            
        except Exception as e:
            logger.error(f"Get connected nodes failed: {e}")
            return {
                "success": False,
                "error": str(e)
            }


class GetEdgesOfNodeTool(OrbitTool):
    """
    Get all relationships/edges connected to a node.
    """
    
    def __init__(self, modernisation_program_id: str, graph_config, ontology, tool_config=None):
        super().__init__(modernisation_program_id, graph_config, ontology, tool_config)
        
        config_loader = ConfigLoader()
        self.graph_client = GraphClient(graph_config, config_loader)
        self.graph_client.connect()
    
    def get_specification(self) -> Dict[str, Any]:
        """Get tool specification for LLM."""
        return {
            "name": "get_edges_of_node",
            "description": (
                "Get all edges/relationships connected to a node. "
                "Optionally filter by edge type. Returns edge details."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "node_id": {
                        "type": "string",
                        "description": "ID of the node"
                    },
                    "node_label": {
                        "type": "string",
                        "description": "Label of the node"
                    },
                    "edge_type": {
                        "type": "string",
                        "description": "Filter by edge type (optional)"
                    },
                    "limit": {
                        "type": "integer",
                        "description": "Maximum number of results (default: 100)"
                    }
                },
                "required": ["node_id", "node_label"]
            }
        }
    
    def execute(self, **kwargs) -> Dict[str, Any]:
        """Execute edges query."""
        node_id = kwargs.get("node_id")
        node_label = kwargs.get("node_label")
        edge_type = kwargs.get("edge_type")
        limit = kwargs.get("limit", 100)
        
        if not node_id or not node_label:
            return {
                "success": False,
                "error": "node_id and node_label are required"
            }
        
        try:
            # Build relationship filter
            if edge_type:
                rel_pattern = f"-[r:{edge_type}]-"
            else:
                rel_pattern = "-[r]-"
            
            query = f"""
            MATCH (n:{node_label} {{id: $node_id}})
            MATCH (n){rel_pattern}(other)
            RETURN 
                type(r) as edge_type,
                properties(r) as edge_properties,
                CASE 
                    WHEN startNode(r) = n THEN 'outgoing'
                    ELSE 'incoming'
                END as direction,
                other.id as other_node_id,
                other.name as other_node_name,
                labels(other) as other_node_labels
            LIMIT $limit
            """
            
            results = self.graph_client.execute_read_transaction(
                query, 
                {"node_id": node_id, "limit": limit}
            )
            
            # Group by edge type
            edges_by_type = {}
            for result in results:
                edge_type_name = result["edge_type"]
                if edge_type_name not in edges_by_type:
                    edges_by_type[edge_type_name] = []
                edges_by_type[edge_type_name].append(result)
            
            return {
                "success": True,
                "node_id": node_id,
                "edge_type_filter": edge_type,
                "total_edges": len(results),
                "edges": results,
                "edges_by_type": edges_by_type
            }
            
        except Exception as e:
            logger.error(f"Get edges of node failed: {e}")
            return {
                "success": False,
                "error": str(e)
            }

