"""
UsageStatsTool: Retrieve usage statistics and access patterns.
"""

from typing import Any, Dict, List
from datetime import datetime, timedelta

from core.tools.base import OrbitTool, ToolExecutionError
from core.graph.client import GraphClient
from core.config.loader import ConfigLoader


class UsageStatsTool(OrbitTool):
    """
    Retrieve usage statistics and access patterns for MicroStrategy objects.
    
    This tool:
    - Gets access counts and patterns
    - Identifies heavily-used and unused objects
    - Provides user access analytics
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
            "name": "usage_statistics",
            "description": (
                "Retrieve usage statistics and access patterns for MicroStrategy objects. "
                "Use this to understand how often objects are accessed and by whom."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "query_type": {
                        "type": "string",
                        "enum": [
                            "object_usage",
                            "user_access",
                            "unused_objects",
                            "most_accessed"
                        ],
                        "description": "Type of usage query"
                    },
                    "node_label": {
                        "type": "string",
                        "description": "Node label (e.g., Report, Dataset)"
                    },
                    "node_properties": {
                        "type": "object",
                        "description": "Properties to identify a specific node"
                    },
                    "user_id": {
                        "type": "string",
                        "description": "User ID (for user_access queries)"
                    },
                    "days": {
                        "type": "integer",
                        "description": "Number of days to look back (default: 30)"
                    },
                    "limit": {
                        "type": "integer",
                        "description": "Maximum number of results"
                    }
                },
                "required": ["query_type"]
            }
        }
    
    def execute(self, **kwargs) -> Dict[str, Any]:
        """
        Execute usage statistics query.
        
        Args:
            query_type: Type of query
            **kwargs: Query-specific parameters
            
        Returns:
            Dictionary with usage statistics
        """
        query_type = kwargs.get("query_type")
        
        try:
            if query_type == "object_usage":
                return self._get_object_usage(kwargs)
            elif query_type == "user_access":
                return self._get_user_access(kwargs)
            elif query_type == "unused_objects":
                return self._get_unused_objects(kwargs)
            elif query_type == "most_accessed":
                return self._get_most_accessed(kwargs)
            else:
                raise ToolExecutionError(
                    f"Unknown query type: {query_type}",
                    "usage_statistics"
                )
        except Exception as e:
            return {
                "success": False,
                "error": str(e)
            }
    
    def _get_object_usage(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """Get usage statistics for a specific object."""
        label = params.get("node_label")
        properties = params.get("node_properties", {})
        days = params.get("days", 30)
        
        if not label or not properties:
            raise ToolExecutionError(
                "node_label and node_properties are required",
                "usage_statistics"
            )
        
        # Build WHERE clause
        where_items = [f"n.{key} = $prop_{key}" for key in properties.keys()]
        where_clause = " AND ".join(where_items)
        
        # Calculate cutoff date
        cutoff = (datetime.utcnow() - timedelta(days=days)).isoformat()
        
        query = f"""
        MATCH (n:{label})-[r:ACCESSED_BY]->(u:User)
        WHERE {where_clause}
        WITH n, u, r
        WHERE r.last_accessed >= $cutoff OR $cutoff IS NULL
        RETURN 
            n as object,
            count(u) as unique_users,
            sum(r.access_count) as total_accesses,
            collect({{
                user: u,
                access_count: r.access_count,
                last_accessed: r.last_accessed
            }}) as user_accesses
        """
        
        parameters = {
            **{f"prop_{key}": value for key, value in properties.items()},
            "cutoff": cutoff
        }
        
        results = self.graph_client.execute_read_transaction(query, parameters)
        
        return {
            "success": True,
            "query_type": "object_usage",
            "days": days,
            "results": results
        }
    
    def _get_user_access(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """Get access patterns for a specific user."""
        user_id = params.get("user_id")
        days = params.get("days", 30)
        limit = params.get("limit", 100)
        
        if not user_id:
            raise ToolExecutionError("user_id is required", "usage_statistics")
        
        cutoff = (datetime.utcnow() - timedelta(days=days)).isoformat()
        
        query = """
        MATCH (u:User {user_id: $user_id})<-[r:ACCESSED_BY]-(obj)
        WHERE r.last_accessed >= $cutoff OR $cutoff IS NULL
        RETURN 
            obj,
            labels(obj) as object_type,
            r.access_count as access_count,
            r.last_accessed as last_accessed
        ORDER BY r.access_count DESC
        LIMIT $limit
        """
        
        parameters = {
            "user_id": user_id,
            "cutoff": cutoff,
            "limit": limit
        }
        
        results = self.graph_client.execute_read_transaction(query, parameters)
        
        return {
            "success": True,
            "query_type": "user_access",
            "user_id": user_id,
            "days": days,
            "count": len(results),
            "results": results
        }
    
    def _get_unused_objects(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """Find objects with no recent access."""
        label = params.get("node_label", "Report")
        days = params.get("days", 180)  # Default 6 months
        limit = params.get("limit", 100)
        
        cutoff = (datetime.utcnow() - timedelta(days=days)).isoformat()
        
        query = f"""
        MATCH (n:{label})
        OPTIONAL MATCH (n)-[r:ACCESSED_BY]->()
        WITH n, max(r.last_accessed) as last_access
        WHERE last_access IS NULL OR last_access < $cutoff
        RETURN 
            n as object,
            last_access,
            CASE 
                WHEN last_access IS NULL THEN 'never'
                ELSE 'not_recent'
            END as status
        ORDER BY last_access ASC
        LIMIT $limit
        """
        
        parameters = {
            "cutoff": cutoff,
            "limit": limit
        }
        
        results = self.graph_client.execute_read_transaction(query, parameters)
        
        return {
            "success": True,
            "query_type": "unused_objects",
            "node_label": label,
            "days": days,
            "count": len(results),
            "results": results
        }
    
    def _get_most_accessed(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """Get most frequently accessed objects."""
        label = params.get("node_label", "Report")
        days = params.get("days", 30)
        limit = params.get("limit", 20)
        
        cutoff = (datetime.utcnow() - timedelta(days=days)).isoformat()
        
        query = f"""
        MATCH (n:{label})-[r:ACCESSED_BY]->()
        WHERE r.last_accessed >= $cutoff
        WITH n, sum(r.access_count) as total_accesses, count(DISTINCT r) as unique_users
        RETURN 
            n as object,
            total_accesses,
            unique_users
        ORDER BY total_accesses DESC
        LIMIT $limit
        """
        
        parameters = {
            "cutoff": cutoff,
            "limit": limit
        }
        
        results = self.graph_client.execute_read_transaction(query, parameters)
        
        return {
            "success": True,
            "query_type": "most_accessed",
            "node_label": label,
            "days": days,
            "count": len(results),
            "results": results
        }

