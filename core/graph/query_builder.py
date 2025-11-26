"""
Cypher query construction utilities.
"""

from typing import Any, Dict, List, Optional, Union


class QueryBuilder:
    """Utility class for building Cypher queries."""
    
    @staticmethod
    def create_node(
        label: str,
        properties: Dict[str, Any],
        return_node: bool = True
    ) -> tuple[str, Dict[str, Any]]:
        """
        Build a CREATE query for a node.
        
        Args:
            label: Node label
            properties: Node properties
            return_node: Whether to return the created node
            
        Returns:
            Tuple of (query_string, parameters)
        """
        query = f"CREATE (n:{label})"
        
        if properties:
            query += " SET n = $properties"
        
        if return_node:
            query += " RETURN n"
        
        return query, {"properties": properties}
    
    @staticmethod
    def merge_node(
        label: str,
        match_properties: Dict[str, Any],
        set_properties: Optional[Dict[str, Any]] = None,
        return_node: bool = True
    ) -> tuple[str, Dict[str, Any]]:
        """
        Build a MERGE query for a node (create or update).
        
        Args:
            label: Node label
            match_properties: Properties to match on
            set_properties: Properties to set on match or create
            return_node: Whether to return the node
            
        Returns:
            Tuple of (query_string, parameters)
        """
        # Build match clause
        match_items = [f"n.{key} = $match_{key}" for key in match_properties.keys()]
        match_clause = ", ".join(match_items)
        
        query = f"MERGE (n:{label} {{{match_clause}}})"
        
        parameters = {f"match_{key}": value for key, value in match_properties.items()}
        
        # Add SET clause if additional properties provided
        if set_properties:
            set_items = [f"n.{key} = $set_{key}" for key in set_properties.keys()]
            query += " SET " + ", ".join(set_items)
            parameters.update({f"set_{key}": value for key, value in set_properties.items()})
        
        if return_node:
            query += " RETURN n"
        
        return query, parameters
    
    @staticmethod
    def find_node(
        label: str,
        properties: Optional[Dict[str, Any]] = None,
        limit: Optional[int] = None
    ) -> tuple[str, Dict[str, Any]]:
        """
        Build a MATCH query to find nodes.
        
        Args:
            label: Node label
            properties: Properties to match (None for all nodes)
            limit: Maximum number of results
            
        Returns:
            Tuple of (query_string, parameters)
        """
        query = f"MATCH (n:{label})"
        parameters = {}
        
        if properties:
            where_items = [f"n.{key} = $prop_{key}" for key in properties.keys()]
            query += " WHERE " + " AND ".join(where_items)
            parameters = {f"prop_{key}": value for key, value in properties.items()}
        
        query += " RETURN n"
        
        if limit:
            query += f" LIMIT {limit}"
        
        return query, parameters
    
    @staticmethod
    def update_node(
        label: str,
        match_properties: Dict[str, Any],
        set_properties: Dict[str, Any],
        return_node: bool = True
    ) -> tuple[str, Dict[str, Any]]:
        """
        Build a query to update a node.
        
        Args:
            label: Node label
            match_properties: Properties to match the node
            set_properties: Properties to update
            return_node: Whether to return the updated node
            
        Returns:
            Tuple of (query_string, parameters)
        """
        # Build WHERE clause
        where_items = [f"n.{key} = $match_{key}" for key in match_properties.keys()]
        where_clause = " AND ".join(where_items)
        
        # Build SET clause
        set_items = [f"n.{key} = $set_{key}" for key in set_properties.keys()]
        set_clause = ", ".join(set_items)
        
        query = f"MATCH (n:{label}) WHERE {where_clause} SET {set_clause}"
        
        parameters = {
            **{f"match_{key}": value for key, value in match_properties.items()},
            **{f"set_{key}": value for key, value in set_properties.items()}
        }
        
        if return_node:
            query += " RETURN n"
        
        return query, parameters
    
    @staticmethod
    def delete_node(
        label: str,
        properties: Dict[str, Any],
        detach: bool = True
    ) -> tuple[str, Dict[str, Any]]:
        """
        Build a query to delete a node.
        
        Args:
            label: Node label
            properties: Properties to match the node
            detach: Whether to detach relationships first
            
        Returns:
            Tuple of (query_string, parameters)
        """
        where_items = [f"n.{key} = $prop_{key}" for key in properties.keys()]
        where_clause = " AND ".join(where_items)
        
        delete_keyword = "DETACH DELETE" if detach else "DELETE"
        query = f"MATCH (n:{label}) WHERE {where_clause} {delete_keyword} n"
        
        parameters = {f"prop_{key}": value for key, value in properties.items()}
        
        return query, parameters
    
    @staticmethod
    def create_relationship(
        from_label: str,
        from_properties: Dict[str, Any],
        to_label: str,
        to_properties: Dict[str, Any],
        rel_type: str,
        rel_properties: Optional[Dict[str, Any]] = None,
        return_rel: bool = True
    ) -> tuple[str, Dict[str, Any]]:
        """
        Build a query to create a relationship between two nodes.
        
        Args:
            from_label: Source node label
            from_properties: Source node match properties
            to_label: Target node label
            to_properties: Target node match properties
            rel_type: Relationship type
            rel_properties: Relationship properties
            return_rel: Whether to return the relationship
            
        Returns:
            Tuple of (query_string, parameters)
        """
        # Build MATCH clause for source node
        from_where = [f"from.{key} = $from_{key}" for key in from_properties.keys()]
        from_clause = " AND ".join(from_where)
        
        # Build MATCH clause for target node
        to_where = [f"to.{key} = $to_{key}" for key in to_properties.keys()]
        to_clause = " AND ".join(to_where)
        
        query = f"""
        MATCH (from:{from_label}) WHERE {from_clause}
        MATCH (to:{to_label}) WHERE {to_clause}
        MERGE (from)-[r:{rel_type}]->(to)
        """
        
        parameters = {
            **{f"from_{key}": value for key, value in from_properties.items()},
            **{f"to_{key}": value for key, value in to_properties.items()}
        }
        
        # Add relationship properties if provided
        if rel_properties:
            set_items = [f"r.{key} = $rel_{key}" for key in rel_properties.keys()]
            query += " SET " + ", ".join(set_items)
            parameters.update({f"rel_{key}": value for key, value in rel_properties.items()})
        
        if return_rel:
            query += " RETURN r, from, to"
        
        return query, parameters
    
    @staticmethod
    def find_relationships(
        from_label: Optional[str] = None,
        to_label: Optional[str] = None,
        rel_type: Optional[str] = None,
        properties: Optional[Dict[str, Any]] = None,
        limit: Optional[int] = None
    ) -> tuple[str, Dict[str, Any]]:
        """
        Build a query to find relationships.
        
        Args:
            from_label: Source node label (optional)
            to_label: Target node label (optional)
            rel_type: Relationship type (optional)
            properties: Relationship properties to match (optional)
            limit: Maximum number of results
            
        Returns:
            Tuple of (query_string, parameters)
        """
        from_pattern = f":{from_label}" if from_label else ""
        to_pattern = f":{to_label}" if to_label else ""
        rel_pattern = f":{rel_type}" if rel_type else ""
        
        query = f"MATCH (from{from_pattern})-[r{rel_pattern}]->(to{to_pattern})"
        parameters = {}
        
        if properties:
            where_items = [f"r.{key} = $prop_{key}" for key in properties.keys()]
            query += " WHERE " + " AND ".join(where_items)
            parameters = {f"prop_{key}": value for key, value in properties.items()}
        
        query += " RETURN r, from, to"
        
        if limit:
            query += f" LIMIT {limit}"
        
        return query, parameters
    
    @staticmethod
    def get_node_by_id(node_id: Union[int, str]) -> tuple[str, Dict[str, Any]]:
        """
        Build a query to get a node by its internal ID or element ID.
        
        Args:
            node_id: Node ID
            
        Returns:
            Tuple of (query_string, parameters)
        """
        if isinstance(node_id, int):
            query = "MATCH (n) WHERE id(n) = $node_id RETURN n"
        else:
            query = "MATCH (n) WHERE elementId(n) = $node_id RETURN n"
        
        return query, {"node_id": node_id}

