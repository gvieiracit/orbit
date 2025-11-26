"""
Graph schema validation and management.
"""

import logging
from typing import List, Dict, Any

from .client import GraphClient
from ..config.ontology_config import OntologyConfig, NodeTypeDefinition


logger = logging.getLogger(__name__)


class SchemaValidator:
    """
    Validates and manages graph database schema based on ontology.
    """
    
    def __init__(self, client: GraphClient, ontology: OntologyConfig):
        """
        Initialize schema validator.
        
        Args:
            client: Graph database client
            ontology: Ontology configuration
        """
        self.client = client
        self.ontology = ontology
    
    def create_indexes(self) -> None:
        """
        Create indexes based on ontology definitions.
        
        This creates indexes for all properties marked as indexed or unique.
        """
        for node_type in self.ontology.node_types:
            for prop in node_type.properties:
                if prop.indexed or prop.unique:
                    self._create_index(node_type.name, prop.name, prop.unique)
    
    def _create_index(self, label: str, property_name: str, unique: bool = False) -> None:
        """
        Create an index on a node property.
        
        Args:
            label: Node label
            property_name: Property name
            unique: Whether to create a unique constraint
        """
        try:
            if unique:
                # Create unique constraint (also creates index)
                query = f"""
                CREATE CONSTRAINT IF NOT EXISTS
                FOR (n:{label})
                REQUIRE n.{property_name} IS UNIQUE
                """
            else:
                # Create regular index
                query = f"""
                CREATE INDEX IF NOT EXISTS
                FOR (n:{label})
                ON (n.{property_name})
                """
            
            self.client.execute_write_transaction(query)
            logger.info(
                f"Created {'unique constraint' if unique else 'index'} "
                f"for {label}.{property_name}"
            )
        except Exception as e:
            logger.error(
                f"Failed to create index for {label}.{property_name}: {e}"
            )
    
    def drop_indexes(self) -> None:
        """
        Drop all indexes and constraints.
        
        Use with caution - typically only needed for schema migrations.
        """
        # Get all constraints
        query = "SHOW CONSTRAINTS"
        try:
            constraints = self.client.execute_read_transaction(query)
            for constraint in constraints:
                name = constraint.get("name")
                if name:
                    drop_query = f"DROP CONSTRAINT {name} IF EXISTS"
                    self.client.execute_write_transaction(drop_query)
                    logger.info(f"Dropped constraint: {name}")
        except Exception as e:
            logger.error(f"Failed to drop constraints: {e}")
        
        # Get all indexes
        query = "SHOW INDEXES"
        try:
            indexes = self.client.execute_read_transaction(query)
            for index in indexes:
                name = index.get("name")
                # Skip constraint-backed indexes (already dropped)
                if name and index.get("type") != "UNIQUE":
                    drop_query = f"DROP INDEX {name} IF EXISTS"
                    self.client.execute_write_transaction(drop_query)
                    logger.info(f"Dropped index: {name}")
        except Exception as e:
            logger.error(f"Failed to drop indexes: {e}")
    
    def validate_schema(self) -> Dict[str, List[str]]:
        """
        Validate current database schema against ontology.
        
        Returns:
            Dictionary with validation results:
            - 'missing_indexes': List of missing indexes
            - 'warnings': List of validation warnings
        """
        results = {
            "missing_indexes": [],
            "warnings": []
        }
        
        # Check for missing indexes
        try:
            query = "SHOW INDEXES"
            existing_indexes = self.client.execute_read_transaction(query)
            
            index_set = set()
            for idx in existing_indexes:
                label = idx.get("labelsOrTypes", [])
                properties = idx.get("properties", [])
                if label and properties:
                    for lbl in label:
                        for prop in properties:
                            index_set.add(f"{lbl}.{prop}")
            
            # Check what should exist per ontology
            for node_type in self.ontology.node_types:
                for prop in node_type.properties:
                    if prop.indexed or prop.unique:
                        key = f"{node_type.name}.{prop.name}"
                        if key not in index_set:
                            results["missing_indexes"].append(key)
        
        except Exception as e:
            results["warnings"].append(f"Failed to validate indexes: {e}")
        
        return results
    
    def get_database_stats(self) -> Dict[str, Any]:
        """
        Get statistics about the database.
        
        Returns:
            Dictionary with database statistics
        """
        stats = {}
        
        # Count nodes by label
        try:
            query = """
            MATCH (n)
            RETURN labels(n) as labels, count(n) as count
            """
            result = self.client.execute_read_transaction(query)
            
            label_counts = {}
            for record in result:
                labels = record.get("labels", [])
                count = record.get("count", 0)
                for label in labels:
                    label_counts[label] = label_counts.get(label, 0) + count
            
            stats["nodes_by_label"] = label_counts
        except Exception as e:
            logger.error(f"Failed to get node counts: {e}")
        
        # Count relationships by type
        try:
            query = """
            MATCH ()-[r]->()
            RETURN type(r) as type, count(r) as count
            """
            result = self.client.execute_read_transaction(query)
            
            rel_counts = {record["type"]: record["count"] for record in result}
            stats["relationships_by_type"] = rel_counts
        except Exception as e:
            logger.error(f"Failed to get relationship counts: {e}")
        
        return stats

