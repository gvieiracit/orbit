"""
Modernisation Programs registry configuration.
"""

from typing import List
from pydantic import BaseModel, Field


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


class ModernisationProgramsConfig(BaseModel):
    """Registry of all available modernisation programs."""
    
    modernisation_programs: List[ModernisationProgramDefinition] = Field(
        default_factory=list,
        description="List of modernisation program definitions"
    )
    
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

