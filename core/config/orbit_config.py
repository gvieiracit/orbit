"""
Global Orbit configuration (config/orbit.yml).
"""

import os
from typing import Literal, Optional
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


class OrbitConfig(BaseModel):
    """Global Orbit application configuration."""
    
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
    
    @field_validator("logging")
    @classmethod
    def validate_logging(cls, v: LoggingConfig) -> LoggingConfig:
        """Ensure file_path is set when output is file."""
        if v.output == "file" and not v.file_path:
            raise ValueError("file_path must be set when output is 'file'")
        return v

