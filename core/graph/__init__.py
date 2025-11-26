"""
Graph database abstraction layer.

Provides a system-agnostic interface to Neo4j graph databases.
"""

from .client import GraphClient
from .operations import GraphOperations
from .query_builder import QueryBuilder
from .schema import SchemaValidator
from .ontology_discovery import discover_ontology, OntologyDiscoveryError

__all__ = [
    "GraphClient",
    "GraphOperations",
    "QueryBuilder",
    "SchemaValidator",
    "discover_ontology",
    "OntologyDiscoveryError",
]

