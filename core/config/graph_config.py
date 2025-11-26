"""
Graph database configuration (systems/<id>/config.yml).
"""

from typing import Optional
from pydantic import BaseModel, Field, field_validator


class GraphConfig(BaseModel):
    """Neo4j graph database connection configuration."""
    
    uri: str = Field(
        description="Neo4j connection URI (e.g., 'bolt://localhost:7687')"
    )
    user: str = Field(
        description="Database username"
    )
    password_env: str = Field(
        description="Environment variable containing the password"
    )
    database: str = Field(
        default="neo4j",
        description="Database name"
    )
    max_connection_lifetime: int = Field(
        default=3600,
        gt=0,
        description="Maximum connection lifetime in seconds"
    )
    max_connection_pool_size: int = Field(
        default=50,
        gt=0,
        description="Maximum size of connection pool"
    )
    connection_acquisition_timeout: int = Field(
        default=60,
        gt=0,
        description="Connection acquisition timeout in seconds"
    )
    encrypted: bool = Field(
        default=False,
        description="Whether to use encrypted connection"
    )
    ontology_sample_size: int = Field(
        default=100,
        gt=0,
        description="Number of nodes to sample for ontology discovery"
    )
    
    @field_validator("uri")
    @classmethod
    def validate_uri(cls, v: str) -> str:
        """Validate Neo4j URI format."""
        valid_schemes = ["bolt://", "neo4j://", "bolt+s://", "neo4j+s://", 
                        "bolt+ssc://", "neo4j+ssc://"]
        if not any(v.startswith(scheme) for scheme in valid_schemes):
            raise ValueError(
                f"Invalid Neo4j URI scheme. Must start with one of: {valid_schemes}"
            )
        return v

