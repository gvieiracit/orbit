"""
High-level graph operations for nodes and relationships.
"""

import logging
from typing import Any, Dict, List, Optional, Union
from datetime import datetime

from .client import GraphClient
from .query_builder import QueryBuilder
from ..config.ontology_config import OntologyConfig


logger = logging.getLogger(__name__)


class GraphOperationsError(Exception):
    """Base exception for graph operations errors."""
    pass


class GraphOperations:
    """
    High-level operations for managing nodes and relationships in the graph.
    """
    
    def __init__(self, client: GraphClient, ontology: OntologyConfig):
        """
        Initialize graph operations.
        
        Args:
            client: Graph database client
            ontology: Ontology configuration for validation
        """
        self.client = client
        self.ontology = ontology
        self.query_builder = QueryBuilder()
    
    def create_node(
        self,
        label: str,
        properties: Dict[str, Any],
        validate: bool = True
    ) -> Dict[str, Any]:
        """
        Create a new node.
        
        Args:
            label: Node label
            properties: Node properties
            validate: Whether to validate against ontology
            
        Returns:
            Created node as dictionary
            
        Raises:
            GraphOperationsError: If validation fails or creation fails
        """
        if validate:
            self._validate_node(label, properties)
        
        # Add metadata
        properties["_created_at"] = datetime.utcnow().isoformat()
        properties["_updated_at"] = datetime.utcnow().isoformat()
        
        query, params = self.query_builder.create_node(label, properties)
        
        try:
            result = self.client.execute_write_transaction(query, params)
            if result:
                return result[0]["n"]
            raise GraphOperationsError("Node creation returned no result")
        except Exception as e:
            raise GraphOperationsError(f"Failed to create node: {e}")
    
    def merge_node(
        self,
        label: str,
        match_properties: Dict[str, Any],
        set_properties: Optional[Dict[str, Any]] = None,
        validate: bool = True
    ) -> tuple[Dict[str, Any], bool]:
        """
        Create or update a node (upsert).
        
        Args:
            label: Node label
            match_properties: Properties to match on
            set_properties: Additional properties to set
            validate: Whether to validate against ontology
            
        Returns:
            Tuple of (node, was_created)
            
        Raises:
            GraphOperationsError: If validation fails or operation fails
        """
        # First check if node exists
        existing = self.find_nodes(label, match_properties, limit=1)
        was_created = len(existing) == 0
        
        all_properties = {**match_properties}
        if set_properties:
            all_properties.update(set_properties)
        
        if validate:
            self._validate_node(label, all_properties)
        
        # Add/update metadata
        if set_properties is None:
            set_properties = {}
        
        if was_created:
            set_properties["_created_at"] = datetime.utcnow().isoformat()
        
        set_properties["_updated_at"] = datetime.utcnow().isoformat()
        
        query, params = self.query_builder.merge_node(
            label, match_properties, set_properties
        )
        
        try:
            result = self.client.execute_write_transaction(query, params)
            if result:
                return result[0]["n"], was_created
            raise GraphOperationsError("Node merge returned no result")
        except Exception as e:
            raise GraphOperationsError(f"Failed to merge node: {e}")
    
    def find_nodes(
        self,
        label: str,
        properties: Optional[Dict[str, Any]] = None,
        limit: Optional[int] = None
    ) -> List[Dict[str, Any]]:
        """
        Find nodes matching criteria.
        
        Args:
            label: Node label
            properties: Properties to match (None for all nodes)
            limit: Maximum number of results
            
        Returns:
            List of matching nodes as dictionaries
        """
        query, params = self.query_builder.find_node(label, properties, limit)
        
        try:
            result = self.client.execute_read_transaction(query, params)
            # Convert Neo4j Node objects to dictionaries
            nodes = []
            for record in result:
                node = record["n"]
                # Convert Node to dict with label and properties
                node_dict = {
                    "label": list(node.labels)[0] if node.labels else label,
                    "properties": dict(node)
                }
                nodes.append(node_dict)
            return nodes
        except Exception as e:
            raise GraphOperationsError(f"Failed to find nodes: {e}")
    
    def update_node(
        self,
        label: str,
        match_properties: Dict[str, Any],
        set_properties: Dict[str, Any],
        validate: bool = True
    ) -> Optional[Dict[str, Any]]:
        """
        Update an existing node.
        
        Args:
            label: Node label
            match_properties: Properties to match the node
            set_properties: Properties to update
            validate: Whether to validate against ontology
            
        Returns:
            Updated node or None if not found
            
        Raises:
            GraphOperationsError: If validation fails or update fails
        """
        if validate:
            self._validate_node(label, set_properties, partial=True)
        
        # Update metadata
        set_properties["_updated_at"] = datetime.utcnow().isoformat()
        
        query, params = self.query_builder.update_node(
            label, match_properties, set_properties
        )
        
        try:
            result = self.client.execute_write_transaction(query, params)
            if result:
                return result[0]["n"]
            return None
        except Exception as e:
            raise GraphOperationsError(f"Failed to update node: {e}")
    
    def delete_node(
        self,
        label: str,
        properties: Dict[str, Any],
        detach: bool = True
    ) -> bool:
        """
        Delete a node.
        
        Args:
            label: Node label
            properties: Properties to match the node
            detach: Whether to detach relationships first
            
        Returns:
            True if node was deleted
        """
        query, params = self.query_builder.delete_node(label, properties, detach)
        
        try:
            self.client.execute_write_transaction(query, params)
            return True
        except Exception as e:
            raise GraphOperationsError(f"Failed to delete node: {e}")
    
    def create_relationship(
        self,
        from_label: str,
        from_properties: Dict[str, Any],
        to_label: str,
        to_properties: Dict[str, Any],
        rel_type: str,
        rel_properties: Optional[Dict[str, Any]] = None,
        validate: bool = True
    ) -> Dict[str, Any]:
        """
        Create a relationship between two nodes.
        
        Args:
            from_label: Source node label
            from_properties: Source node match properties
            to_label: Target node label
            to_properties: Target node match properties
            rel_type: Relationship type
            rel_properties: Relationship properties
            validate: Whether to validate against ontology
            
        Returns:
            Dictionary with relationship, source node, and target node
            
        Raises:
            GraphOperationsError: If validation fails or creation fails
        """
        if validate:
            self._validate_relationship(rel_type, from_label, to_label)
        
        if rel_properties is None:
            rel_properties = {}
        
        # Add metadata
        rel_properties["_created_at"] = datetime.utcnow().isoformat()
        
        query, params = self.query_builder.create_relationship(
            from_label, from_properties,
            to_label, to_properties,
            rel_type, rel_properties
        )
        
        try:
            result = self.client.execute_write_transaction(query, params)
            if result:
                return {
                    "relationship": result[0]["r"],
                    "from_node": result[0]["from"],
                    "to_node": result[0]["to"]
                }
            raise GraphOperationsError("Relationship creation returned no result")
        except Exception as e:
            raise GraphOperationsError(f"Failed to create relationship: {e}")
    
    def find_relationships(
        self,
        from_label: Optional[str] = None,
        to_label: Optional[str] = None,
        rel_type: Optional[str] = None,
        properties: Optional[Dict[str, Any]] = None,
        limit: Optional[int] = None
    ) -> List[Dict[str, Any]]:
        """
        Find relationships matching criteria.
        
        Args:
            from_label: Source node label (optional)
            to_label: Target node label (optional)
            rel_type: Relationship type (optional)
            properties: Relationship properties to match (optional)
            limit: Maximum number of results
            
        Returns:
            List of dictionaries with relationship, from_node, and to_node
        """
        query, params = self.query_builder.find_relationships(
            from_label, to_label, rel_type, properties, limit
        )
        
        try:
            result = self.client.execute_read_transaction(query, params)
            return [
                {
                    "relationship": record["r"],
                    "from_node": record["from"],
                    "to_node": record["to"]
                }
                for record in result
            ]
        except Exception as e:
            raise GraphOperationsError(f"Failed to find relationships: {e}")
    
    def find_similar_nodes(
        self,
        label: str,
        properties: Dict[str, Any],
        threshold: float = 0.8
    ) -> List[Dict[str, Any]]:
        """
        Find nodes similar to given properties (for deduplication).
        
        This is a simple implementation that matches on key properties.
        In production, you might use fuzzy matching or vector similarity.
        
        Args:
            label: Node label
            properties: Properties to match
            threshold: Similarity threshold (not used in simple implementation)
            
        Returns:
            List of similar nodes
        """
        # For now, implement simple exact match on key properties
        # In future, can add fuzzy matching, embeddings, etc.
        
        # Try to find nodes with matching key identifiers
        key_props = {}
        for key in ["id", "name", "title", "identifier"]:
            if key in properties:
                key_props[key] = properties[key]
        
        if not key_props:
            return []
        
        return self.find_nodes(label, key_props)
    
    def _validate_node(
        self,
        label: str,
        properties: Dict[str, Any],
        partial: bool = False
    ) -> None:
        """
        Validate node against ontology.
        
        Args:
            label: Node label
            properties: Node properties
            partial: Whether this is a partial update (skip required check)
            
        Raises:
            GraphOperationsError: If validation fails
        """
        node_type = self.ontology.get_node_type(label)
        if node_type is None:
            logger.warning(f"Node type '{label}' not found in ontology")
            return  # Allow unknown types
        
        # Check required properties
        if not partial:
            for prop_def in node_type.get_required_properties():
                if prop_def.name not in properties:
                    raise GraphOperationsError(
                        f"Required property '{prop_def.name}' missing for node type '{label}'"
                    )
    
    def _validate_relationship(
        self,
        rel_type: str,
        from_label: str,
        to_label: str
    ) -> None:
        """
        Validate relationship against ontology.
        
        Args:
            rel_type: Relationship type
            from_label: Source node label
            to_label: Target node label
            
        Raises:
            GraphOperationsError: If validation fails
        """
        if not self.ontology.validate_relationship(rel_type, from_label, to_label):
            logger.warning(
                f"Relationship '{rel_type}' from '{from_label}' to '{to_label}' "
                f"not defined in ontology"
            )
            # Allow it anyway for flexibility

