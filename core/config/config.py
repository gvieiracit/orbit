"""
Unified Orbit configuration (config.yml in root).
Combines global configuration and modernisation programs registry.
"""

import os
from typing import List, Literal, Optional
from pydantic import BaseModel, Field, field_validator


class LLMConfig(BaseModel):
    """LLM provider configuration."""
    
    provider: Literal["openai", "anthropic", "azure"] = Field(
        default="openai",
        description="LLM provider to use"
    )
    model: str = Field(
        default="gpt-4",
        description="Model identifier"
    )
    temperature: float = Field(
        default=0.7,
        ge=0.0,
        le=2.0,
        description="Sampling temperature"
    )
    max_tokens: int = Field(
        default=4096,
        gt=0,
        description="Maximum tokens in response"
    )
    timeout: int = Field(
        default=30,
        gt=0,
        description="Request timeout in seconds"
    )
    retries: int = Field(
        default=3,
        ge=0,
        description="Number of retry attempts"
    )
    api_key_env: str = Field(
        default="ORBIT_LLM_API_KEY",
        description="Environment variable for API key"
    )
    base_url: Optional[str] = Field(
        default=None,
        description="Custom base URL for API (e.g., for LiteLLM proxy)"
    )


class LoggingConfig(BaseModel):
    """Logging configuration."""
    
    level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = Field(
        default_factory=lambda: os.getenv("ORBIT_LOG_LEVEL", "INFO"),
        description="Log level (can be overridden by ORBIT_LOG_LEVEL env var)"
    )
    format: Literal["text", "json"] = Field(
        default="text",
        description="Log output format"
    )
    output: Literal["stdout", "file"] = Field(
        default="stdout",
        description="Log output destination"
    )
    file_path: Optional[str] = Field(
        default=None,
        description="Log file path (when output=file)"
    )


class FeaturesConfig(BaseModel):
    """Feature flags."""
    
    enable_caching: bool = Field(
        default=True,
        description="Enable response caching"
    )
    enable_metrics: bool = Field(
        default=True,
        description="Enable metrics collection"
    )
    enable_tracing: bool = Field(
        default=False,
        description="Enable detailed tracing"
    )


class ModernisationProgramDefinition(BaseModel):
    """Definition of a modernisation program module."""
    
    id: str = Field(
        description="Unique modernisation program identifier (e.g., 'microstrategy')"
    )
    label: str = Field(
        description="Human-readable name (e.g., 'MicroStrategy')"
    )
    path: str = Field(
        description="Path to modernisation program module (e.g., 'modernisation_programs/microstrategy')"
    )
    enabled: bool = Field(
        default=True,
        description="Whether this modernisation program is enabled"
    )
    
    def __hash__(self):
        """Make ModernisationProgramDefinition hashable for use in sets."""
        return hash(self.id)


class Config(BaseModel):
    """
    Unified Orbit configuration.
    
    Combines global settings (LLM, logging, features) with modernisation programs registry.
    """
    
    llm: LLMConfig = Field(
        default_factory=LLMConfig,
        description="LLM provider settings"
    )
    logging: LoggingConfig = Field(
        default_factory=LoggingConfig,
        description="Logging configuration"
    )
    features: FeaturesConfig = Field(
        default_factory=FeaturesConfig,
        description="Feature flags"
    )
    environment: Literal["development", "staging", "production"] = Field(
        default="development",
        description="Runtime environment"
    )
    modernisation_programs: List[ModernisationProgramDefinition] = Field(
        default_factory=list,
        description="List of modernisation program definitions"
    )
    
    @field_validator("logging")
    @classmethod
    def validate_logging(cls, v: LoggingConfig) -> LoggingConfig:
        """Ensure file_path is set when output is file."""
        if v.output == "file" and not v.file_path:
            raise ValueError("file_path must be set when output is 'file'")
        return v
    
    def get_enabled_modernisation_programs(self) -> List[ModernisationProgramDefinition]:
        """
        Get list of enabled modernisation programs.
        
        Returns:
            List of enabled ModernisationProgramDefinition objects
        """
        return [s for s in self.modernisation_programs if s.enabled]
    
    def get_modernisation_program(self, modernisation_program_id: str) -> ModernisationProgramDefinition:
        """
        Get modernisation program definition by ID.
        
        Args:
            modernisation_program_id: Modernisation program identifier
            
        Returns:
            ModernisationProgramDefinition object
            
        Raises:
            ValueError: If modernisation program not found
        """
        for program in self.modernisation_programs:
            if program.id == modernisation_program_id:
                return program
        raise ValueError(f"Modernisation program not found: {modernisation_program_id}")
    
    def is_modernisation_program_enabled(self, modernisation_program_id: str) -> bool:
        """
        Check if a modernisation program is enabled.
        
        Args:
            modernisation_program_id: Modernisation program identifier
            
        Returns:
            True if modernisation program exists and is enabled
        """
        try:
            program = self.get_modernisation_program(modernisation_program_id)
            return program.enabled
        except ValueError:
            return False

