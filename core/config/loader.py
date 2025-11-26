"""
Generic YAML configuration file loader with validation.
"""

import os
from pathlib import Path
from typing import Any, Dict, Optional, Type, TypeVar
import yaml
from pydantic import BaseModel, ValidationError


T = TypeVar("T", bound=BaseModel)


class ConfigurationError(Exception):
    """Raised when configuration loading or validation fails."""
    pass


class ConfigLoader:
    """Loads and validates YAML configuration files."""
    
    def __init__(self, base_path: Optional[Path] = None):
        """
        Initialize the configuration loader.
        
        Args:
            base_path: Base directory for resolving relative paths.
                      Defaults to project root (parent of core/).
        """
        if base_path is None:
            # Default to project root
            current_file = Path(__file__).resolve()
            self.base_path = current_file.parent.parent.parent
        else:
            self.base_path = Path(base_path).resolve()
    
    def load_yaml(self, file_path: str | Path) -> Dict[str, Any]:
        """
        Load a YAML file and return its contents as a dictionary.
        
        Args:
            file_path: Path to YAML file (relative to base_path or absolute)
            
        Returns:
            Dictionary containing the YAML contents
            
        Raises:
            ConfigurationError: If file not found or invalid YAML
        """
        path = self._resolve_path(file_path)
        
        if not path.exists():
            raise ConfigurationError(f"Configuration file not found: {path}")
        
        try:
            with open(path, "r", encoding="utf-8") as f:
                content = yaml.safe_load(f)
                return content if content is not None else {}
        except yaml.YAMLError as e:
            raise ConfigurationError(f"Invalid YAML in {path}: {e}")
        except Exception as e:
            raise ConfigurationError(f"Failed to read {path}: {e}")
    
    def load_and_validate(
        self,
        file_path: str | Path,
        model_class: Type[T]
    ) -> T:
        """
        Load a YAML file and validate it against a Pydantic model.
        
        Args:
            file_path: Path to YAML file
            model_class: Pydantic model class for validation
            
        Returns:
            Validated model instance
            
        Raises:
            ConfigurationError: If validation fails
        """
        raw_data = self.load_yaml(file_path)
        
        try:
            return model_class(**raw_data)
        except ValidationError as e:
            raise ConfigurationError(
                f"Configuration validation failed for {file_path}:\n{e}"
            )
    
    def _resolve_path(self, file_path: str | Path) -> Path:
        """
        Resolve a file path relative to base_path.
        
        Args:
            file_path: Path to resolve
            
        Returns:
            Absolute path
        """
        path = Path(file_path)
        
        if path.is_absolute():
            return path
        
        return self.base_path / path
    
    def resolve_env_var(self, env_var_name: str) -> str:
        """
        Resolve an environment variable.
        
        Args:
            env_var_name: Name of environment variable
            
        Returns:
            Environment variable value
            
        Raises:
            ConfigurationError: If environment variable not found
        """
        value = os.getenv(env_var_name)
        if value is None:
            raise ConfigurationError(
                f"Required environment variable not set: {env_var_name}"
            )
        return value

