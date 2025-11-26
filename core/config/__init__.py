"""
Configuration management for Orbit.

Handles loading and validation of all configuration files:
- config.yml: Main configuration (global settings + modernisation programs registry)
- modernisation_programs/<id>/config.yml: Program-level graph database configs
- Ontology is auto-discovered from graph database
"""

from .loader import ConfigLoader
from .config import Config, LLMConfig, LoggingConfig, FeaturesConfig, ModernisationProgramDefinition
from .orbit_config import OrbitConfig  # Keep for backward compatibility temporarily
from .modernisation_programs_config import ModernisationProgramsConfig
from .graph_config import GraphConfig
from .ontology_config import OntologyConfig

__all__ = [
    "ConfigLoader",
    "Config",
    "LLMConfig",
    "LoggingConfig",
    "FeaturesConfig",
    "ModernisationProgramDefinition",
    "OrbitConfig",  # Backward compatibility
    "ModernisationProgramsConfig",
    "GraphConfig",
    "OntologyConfig",
]

