"""
Automatic ontology discovery from Neo4j graph database.

This module discovers the ontology (schema) from an existing Neo4j database by:
1. Querying for all node labels and relationship types
2. Sampling nodes to discover properties and infer types
3. Building an OntologyConfig object in memory
"""

import logging
from typing import List, Dict, Any, Set
from datetime import datetime

from .client import GraphClient
from ..config.ontology_config import (
    OntologyConfig, 
    NodeTypeDefinition, 
    RelationshipTypeDefinition,
    PropertyDefinition
)


logger = logging.getLogger(__name__)


class OntologyDiscoveryError(Exception):
    """Raised when ontology discovery fails."""
    pass


def discover_ontology(
    graph_client: GraphClient,
    modernisation_program_id: str,
    sample_size: int = 100
) -> OntologyConfig:
    """
    Discover ontology from Neo4j database.
    
    Args:
        graph_client: Connected graph database client
        modernisation_program_id: Modernisation program identifier
        sample_size: Number of nodes to sample for each label
        
    Returns:
        Discovered OntologyConfig
        
    Raises:
        OntologyDiscoveryError: If discovery fails
    """
    try:
        logger.info(f"Discovering ontology for system: {modernisation_program_id}")
        
        # Discover all labels and relationship types
        labels = _discover_labels(graph_client)
        relationship_types = _discover_relationship_types(graph_client)
        
        logger.info(f"Found {len(labels)} node labels and {len(relationship_types)} relationship types")
        
        # Discover node type definitions
        node_types = _discover_node_types(graph_client, labels, sample_size)
        
        # Discover relationship type definitions
        rel_types = _discover_relationship_type_definitions(
            graph_client, 
            relationship_types, 
            sample_size
        )
        
        ontology = OntologyConfig(
            modernisation_program_id=modernisation_program_id,
            node_types=node_types,
            relationship_types=rel_types
        )
        
        logger.info(
            f"Ontology discovery complete: {len(node_types)} node types, "
            f"{len(rel_types)} relationship types"
        )
        
        return ontology
        
    except Exception as e:
        raise OntologyDiscoveryError(f"Failed to discover ontology: {e}")


def _discover_labels(graph_client: GraphClient) -> List[str]:
    """Discover all node labels in the database."""
    query = "CALL db.labels()"
    try:
        result = graph_client.execute_read_transaction(query)
        labels = [record["label"] for record in result]
        return labels
    except Exception as e:
        logger.error(f"Failed to discover labels: {e}")
        return []


def _discover_relationship_types(graph_client: GraphClient) -> List[str]:
    """Discover all relationship types in the database."""
    query = "CALL db.relationshipTypes()"
    try:
        result = graph_client.execute_read_transaction(query)
        rel_types = [record["relationshipType"] for record in result]
        return rel_types
    except Exception as e:
        logger.error(f"Failed to discover relationship types: {e}")
        return []


def _discover_node_types(
    graph_client: GraphClient,
    labels: List[str],
    sample_size: int
) -> List[NodeTypeDefinition]:
    """
    Discover node type definitions by sampling nodes.
    
    Args:
        graph_client: Graph client
        labels: List of node labels
        sample_size: Number of nodes to sample per label
        
    Returns:
        List of NodeTypeDefinition objects
    """
    node_types = []
    
    for label in labels:
        try:
            # Sample nodes for this label
            query = f"""
            MATCH (n:{label})
            RETURN n
            LIMIT {sample_size}
            """
            
            result = graph_client.execute_read_transaction(query)
            
            if not result:
                logger.warning(f"No nodes found for label: {label}")
                continue
            
            # Collect all properties from sampled nodes with their actual types
            properties_data = {}
            
            for record in result:
                node = record.get("n", {})
                for key, value in node.items():
                    if key.startswith("_"):
                        # Skip internal properties
                        continue
                    
                    if key not in properties_data:
                        properties_data[key] = {
                            'values': [],
                            'types': []
                        }
                    properties_data[key]['values'].append(value)
                    # Store the actual Python type from Neo4j
                    properties_data[key]['types'].append(type(value).__name__)
            
            # Build property definitions
            properties = []
            for prop_name, prop_data in properties_data.items():
                values = prop_data['values']
                python_types = prop_data['types']
                
                # Map Python types to our schema types
                prop_type = _map_python_type_to_schema(python_types)
                
                # Check if property appears in all sampled nodes (required)
                is_required = len(values) == len(result)
                
                # Check if values are unique
                is_unique = len(values) == len(set(str(v) for v in values if v is not None))
                
                # Common ID/key fields should be indexed
                is_indexed = prop_name.lower() in ["id", "name", "key", "uuid"]
                
                properties.append(PropertyDefinition(
                    name=prop_name,
                    type=prop_type,
                    required=is_required,
                    unique=is_unique and is_required,
                    indexed=is_indexed or is_unique
                ))
            
            node_types.append(NodeTypeDefinition(
                name=label,
                properties=properties
            ))
            
            logger.info(f"Discovered node type '{label}' with {len(properties)} properties")
            
        except Exception as e:
            logger.error(f"Failed to discover properties for label '{label}': {e}")
            continue
    
    return node_types


def _discover_relationship_type_definitions(
    graph_client: GraphClient,
    rel_types: List[str],
    sample_size: int
) -> List[RelationshipTypeDefinition]:
    """
    Discover relationship type definitions by sampling relationships.
    
    Args:
        graph_client: Graph client
        rel_types: List of relationship types
        sample_size: Number of relationships to sample per type
        
    Returns:
        List of RelationshipTypeDefinition objects
    """
    rel_type_defs = []
    
    for rel_type in rel_types:
        try:
            # Sample relationships for this type (no need to return properties)
            query = f"""
            MATCH (a)-[r:{rel_type}]->(b)
            RETURN labels(a) as from_labels, labels(b) as to_labels
            LIMIT {sample_size}
            """
            
            result = graph_client.execute_read_transaction(query)
            
            if not result:
                logger.warning(f"No relationships found for type: {rel_type}")
                continue
            
            # Determine most common from/to node labels
            from_labels_count: Dict[str, int] = {}
            to_labels_count: Dict[str, int] = {}
            
            for record in result:
                # Track from/to labels
                from_labels = record.get("from_labels", [])
                to_labels = record.get("to_labels", [])
                
                if from_labels:
                    # Take first label (primary label)
                    from_label = from_labels[0]
                    from_labels_count[from_label] = from_labels_count.get(from_label, 0) + 1
                
                if to_labels:
                    to_label = to_labels[0]
                    to_labels_count[to_label] = to_labels_count.get(to_label, 0) + 1
            
            # Determine most common from/to labels
            from_node = max(from_labels_count.items(), key=lambda x: x[1])[0] if from_labels_count else "Node"
            to_node = max(to_labels_count.items(), key=lambda x: x[1])[0] if to_labels_count else "Node"
            
            # Create relationship definition without properties
            rel_type_defs.append(RelationshipTypeDefinition(
                name=rel_type,
                from_node=from_node,
                to_node=to_node
                # properties defaults to empty list
            ))
            
            logger.info(
                f"Discovered relationship type '{rel_type}' "
                f"({from_node} -> {to_node})"
            )
            
        except Exception as e:
            logger.error(f"Failed to discover relationship type '{rel_type}': {e}")
            continue
    
    return rel_type_defs


def _map_python_type_to_schema(python_types: List[str]) -> str:
    """
    Map Python types returned from Neo4j to schema types.
    
    Args:
        python_types: List of Python type names (e.g., ['str', 'str', 'NoneType'])
        
    Returns:
        Schema type (string, integer, float, boolean, datetime, array)
    """
    # Filter out NoneType
    non_none_types = [t for t in python_types if t != 'NoneType']
    
    if not non_none_types:
        return "string"
    
    # Get the most common type
    type_counts = {}
    for t in non_none_types:
        type_counts[t] = type_counts.get(t, 0) + 1
    
    most_common_type = max(type_counts.items(), key=lambda x: x[1])[0]
    
    # Map Python types to schema types
    type_mapping = {
        'str': 'string',
        'int': 'integer',
        'float': 'float',
        'bool': 'boolean',
        'list': 'array',
        'tuple': 'array',
        'dict': 'string',  # Neo4j nested objects, store as string
        'DateTime': 'datetime',  # Neo4j DateTime type
        'Date': 'datetime',      # Neo4j Date type
        'Time': 'datetime',      # Neo4j Time type
        'LocalDateTime': 'datetime',  # Neo4j LocalDateTime type
        'Duration': 'string',    # Neo4j Duration, store as string
    }
    
    return type_mapping.get(most_common_type, 'string')


def _infer_property_type(values: List[Any], property_name: str = None) -> str:
    """
    Infer property type from a list of values.
    
    Args:
        values: List of property values
        property_name: Optional property name for additional hints
        
    Returns:
        Property type as string (string, integer, float, boolean, datetime, array)
    """
    # Filter out None values
    non_none_values = [v for v in values if v is not None]
    
    if not non_none_values:
        return "string"
    
    # Use property name as a hint for datetime fields
    if property_name:
        datetime_name_patterns = [
            'date', 'time', 'timestamp', 'created', 'updated', 'modified',
            'deleted', 'expires', 'expired', 'scheduled', 'published',
            '_at', '_on', '_date', '_time'
        ]
        if any(pattern in property_name.lower() for pattern in datetime_name_patterns):
            # Check if values look like datetimes
            sample_values = non_none_values[:5]  # Check first 5 values
            if all(isinstance(v, str) and _looks_like_datetime(v) for v in sample_values):
                return "datetime"
    
    # Check types
    types_seen = set()
    for value in non_none_values:
        if isinstance(value, bool):
            types_seen.add("boolean")
        elif isinstance(value, int):
            types_seen.add("integer")
        elif isinstance(value, float):
            types_seen.add("float")
        elif isinstance(value, (list, tuple)):
            types_seen.add("array")
        elif isinstance(value, datetime):
            types_seen.add("datetime")
        elif isinstance(value, str):
            # Check if it looks like a datetime
            if _looks_like_datetime(value):
                types_seen.add("datetime")
            else:
                types_seen.add("string")
        else:
            types_seen.add("string")
    
    # Determine most specific type
    if "boolean" in types_seen and len(types_seen) == 1:
        return "boolean"
    elif "datetime" in types_seen:
        return "datetime"
    elif "array" in types_seen:
        return "array"
    elif "float" in types_seen:
        return "float"
    elif "integer" in types_seen and "float" not in types_seen:
        return "integer"
    else:
        return "string"


def _looks_like_datetime(value: str) -> bool:
    """Check if a string looks like a datetime."""
    import re
    
    # Common datetime patterns to match
    datetime_patterns = [
        r'^\d{4}-\d{2}-\d{2}',  # Starts with YYYY-MM-DD
        r'^\d{4}/\d{2}/\d{2}',  # Starts with YYYY/MM/DD
        r'^\d{2}-\d{2}-\d{4}',  # Starts with DD-MM-YYYY
        r'^\d{2}/\d{2}/\d{4}',  # Starts with DD/MM/YYYY
        r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}',  # ISO format with time
        r'^\d{10}$',  # Unix timestamp (10 digits)
        r'^\d{13}$',  # Unix timestamp in milliseconds (13 digits)
    ]
    
    # Check if value matches any datetime pattern
    for pattern in datetime_patterns:
        if re.search(pattern, value):
            return True
    
    # Check for common datetime property names in the actual value
    # (in case Neo4j stores it as a string representation)
    if any(indicator in value.lower() for indicator in ['utc', 'gmt', 'z+', 'z-']):
        return True
    
    return False

