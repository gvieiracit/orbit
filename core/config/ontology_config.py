"""
Ontology configuration (systems/<id>/ontology.yml).
"""

from typing import List, Optional, Literal
from pydantic import BaseModel, Field


class PropertyDefinition(BaseModel):
    """Property definition for a node or relationship."""
    
    name: str = Field(
        description="Property name"
    )
    type: Literal["string", "integer", "float", "boolean", "datetime", "array"] = Field(
        description="Property data type"
    )
    required: bool = Field(
        default=False,
        description="Whether this property is required"
    )
    unique: bool = Field(
        default=False,
        description="Whether this property must be unique"
    )
    indexed: bool = Field(
        default=False,
        description="Whether to create an index on this property"
    )
    description: Optional[str] = Field(
        default=None,
        description="Human-readable description"
    )


class NodeTypeDefinition(BaseModel):
    """Node type definition."""
    
    name: str = Field(
        description="Node type name (label in Neo4j)"
    )
    properties: List[PropertyDefinition] = Field(
        default_factory=list,
        description="List of properties for this node type"
    )
    description: Optional[str] = Field(
        default=None,
        description="Human-readable description"
    )
    
    def get_required_properties(self) -> List[PropertyDefinition]:
        """Get list of required properties."""
        return [p for p in self.properties if p.required]
    
    def get_property(self, name: str) -> Optional[PropertyDefinition]:
        """Get property by name."""
        for prop in self.properties:
            if prop.name == name:
                return prop
        return None


class RelationshipTypeDefinition(BaseModel):
    """Relationship type definition."""
    
    name: str = Field(
        description="Relationship type name"
    )
    from_node: str = Field(
        alias="from",
        description="Source node type"
    )
    to_node: str = Field(
        alias="to",
        description="Target node type"
    )
    properties: List[PropertyDefinition] = Field(
        default_factory=list,
        description="List of properties for this relationship type"
    )
    description: Optional[str] = Field(
        default=None,
        description="Human-readable description"
    )
    
    class Config:
        populate_by_name = True


class OntologyConfig(BaseModel):
    """Complete ontology definition for a system."""
    
    modernisation_program_id: str = Field(
        description="Modernisation program identifier this ontology belongs to"
    )
    node_types: List[NodeTypeDefinition] = Field(
        default_factory=list,
        description="List of node type definitions"
    )
    relationship_types: List[RelationshipTypeDefinition] = Field(
        default_factory=list,
        description="List of relationship type definitions"
    )
    
    def get_node_type(self, name: str) -> Optional[NodeTypeDefinition]:
        """
        Get node type definition by name.
        
        Args:
            name: Node type name
            
        Returns:
            NodeTypeDefinition if found, None otherwise
        """
        for node_type in self.node_types:
            if node_type.name == name:
                return node_type
        return None
    
    def get_relationship_type(self, name: str) -> Optional[RelationshipTypeDefinition]:
        """
        Get relationship type definition by name.
        
        Args:
            name: Relationship type name
            
        Returns:
            RelationshipTypeDefinition if found, None otherwise
        """
        for rel_type in self.relationship_types:
            if rel_type.name == name:
                return rel_type
        return None
    
    def validate_relationship(
        self,
        rel_type: str,
        from_node_type: str,
        to_node_type: str
    ) -> bool:
        """
        Validate that a relationship between two node types is allowed.
        
        Args:
            rel_type: Relationship type name
            from_node_type: Source node type
            to_node_type: Target node type
            
        Returns:
            True if relationship is valid, False otherwise
        """
        rel_def = self.get_relationship_type(rel_type)
        if rel_def is None:
            return False
        
        return (rel_def.from_node == from_node_type and 
                rel_def.to_node == to_node_type)

