"""
Prompt management and template loading.
"""

import logging
import re
from pathlib import Path
from typing import Dict, Optional, List

from ..config.loader import ConfigLoader
from ..config.ontology_config import OntologyConfig


logger = logging.getLogger(__name__)


class PromptManager:
    """
    Manages prompt templates for LLM interactions.
    
    Loads and merges global prompts with system-specific prompts.
    """
    
    def __init__(self, config_loader: ConfigLoader, tool_registry=None):
        """
        Initialize prompt manager.
        
        Args:
            config_loader: Configuration loader
            tool_registry: Optional tool registry for generating tool documentation
        """
        self.config_loader = config_loader
        self.tool_registry = tool_registry
        self._prompt_cache: Dict[str, str] = {}
    
    def load_process_prompt(
        self,
        modernisation_program_id: Optional[str] = None
    ) -> str:
        """
        Load prompt for process() loop.
        
        Note: This method is deprecated as the process command has been removed.
        Kept for backward compatibility.
        
        Args:
            modernisation_program_id: Modernisation program identifier (for program-specific prompts)
            
        Returns:
            Complete prompt text
        """
        cache_key = f"process_{modernisation_program_id or 'global'}"
        
        if cache_key in self._prompt_cache:
            return self._prompt_cache[cache_key]
        
        # Load global prompt (if it exists)
        global_prompt = self._load_prompt_file("prompts/global/process.md", required=False)
        
        # Load modernisation program-specific prompt if provided
        program_prompt = ""
        ontology = None
        
        if modernisation_program_id:
            program_path = f"modernisation_programs/{modernisation_program_id}/prompts/process.md"
            program_prompt = self._load_prompt_file(program_path, required=False)
            
            # Get ontology from tool registry if available
            if self.tool_registry:
                try:
                    ontology = self._get_ontology_from_registry(modernisation_program_id)
                except Exception as e:
                    logger.debug(f"Could not get ontology from registry for {modernisation_program_id}: {e}")
        
        # Merge prompts with section replacement and injection
        full_prompt = self._merge_prompts_with_sections(
            global_prompt,
            program_prompt,
            modernisation_program_id=modernisation_program_id,
            ontology=ontology
        )
        
        self._prompt_cache[cache_key] = full_prompt
        return full_prompt
    
    def load_ask_prompt(
        self,
        modernisation_program_id: Optional[str] = None
    ) -> str:
        """
        Load prompt for question answering (used by chat/interactive commands).
        
        Args:
            modernisation_program_id: Modernisation program identifier (for program-specific prompts)
            
        Returns:
            Complete prompt text
        """
        cache_key = f"ask_{modernisation_program_id or 'global'}"
        
        if cache_key in self._prompt_cache:
            return self._prompt_cache[cache_key]
        
        # Load global prompt
        global_prompt = self._load_prompt_file("prompts/global/ask.md")
        
        # Load modernisation program-specific prompt and ontology if provided
        program_prompt = ""
        ontology = None
        
        if modernisation_program_id:
            program_path = f"modernisation_programs/{modernisation_program_id}/prompt.md"
            program_prompt = self._load_prompt_file(program_path, required=False)
            
            # Get ontology from tool registry (it's already been discovered)
            if self.tool_registry:
                try:
                    ontology = self._get_ontology_from_registry(modernisation_program_id)
                except Exception as e:
                    logger.debug(f"Could not get ontology from registry for {modernisation_program_id}: {e}")
        
        # Merge prompts with section replacement and injection
        full_prompt = self._merge_prompts_with_sections(
            global_prompt,
            program_prompt,
            modernisation_program_id=modernisation_program_id,
            ontology=ontology
        )
        
        self._prompt_cache[cache_key] = full_prompt
        return full_prompt
    
    def _load_prompt_file(self, path: str, required: bool = True) -> str:
        """
        Load a prompt file.
        
        Args:
            path: Path to prompt file
            required: Whether the file is required
            
        Returns:
            Prompt text
        """
        file_path = self.config_loader._resolve_path(path)
        
        if not file_path.exists():
            if required:
                logger.error(f"Required prompt file not found: {path}")
                return ""
            else:
                logger.debug(f"Optional prompt file not found: {path}")
                return ""
        
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                content = f.read()
            logger.debug(f"Loaded prompt from: {path}")
            return content
        except Exception as e:
            logger.error(f"Failed to load prompt from {path}: {e}")
            return ""
    
    def generate_ontology_section(self, ontology: OntologyConfig) -> str:
        """
        Generate markdown documentation for ontology.
        
        Args:
            ontology: Ontology configuration
            
        Returns:
            Markdown formatted ontology documentation
        """
        lines = ["## Graph Structure (Ontology)", ""]
        
        # Node Types
        lines.append("### Node Types")
        for node_type in ontology.node_types:
            desc = node_type.description or ""
            lines.append(f"- **{node_type.name}**: {desc}")
        lines.append("")
        
        # Key Relationships
        lines.append("### Key Relationships")
        for rel_type in ontology.relationship_types:
            desc = rel_type.description or ""
            lines.append(
                f"- `{rel_type.from_node} -[{rel_type.name}]-> {rel_type.to_node}` - {desc}"
            )
        lines.append("")
        
        return "\n".join(lines)
    
    def _parse_sections(self, content: str) -> Dict[str, str]:
        """
        Parse section markers in prompt content.
        
        Markers format: <!-- SECTION:name -->content<!-- /SECTION:name -->
        
        Args:
            content: Prompt content with section markers
            
        Returns:
            Dictionary mapping section names to content
        """
        sections = {}
        pattern = r'<!-- SECTION:(\w+) -->(.*?)<!-- /SECTION:\1 -->'
        matches = re.finditer(pattern, content, re.DOTALL)
        
        for match in matches:
            section_name = match.group(1)
            section_content = match.group(2).strip()
            sections[section_name] = section_content
        
        return sections
    
    def _merge_prompts_with_sections(
        self,
        global_prompt: str,
        program_prompt: str,
        modernisation_program_id: Optional[str] = None,
        ontology: Optional[OntologyConfig] = None
    ) -> str:
        """
        Merge global and modernisation program prompts, handling section replacements.
        
        Args:
            global_prompt: Global prompt template
            program_prompt: Modernisation program-specific prompt (can be empty)
            modernisation_program_id: Modernisation program identifier for injections
            ontology: Ontology config for injection
            
        Returns:
            Merged prompt with replacements and injections
        """
        # Parse sections from both prompts
        global_sections = self._parse_sections(global_prompt)
        program_sections = self._parse_sections(program_prompt) if program_prompt else {}
        
        # Start with global prompt
        result = global_prompt
        
        # Replace sections where modernisation program overrides exist
        for section_name, program_content in program_sections.items():
            # Find and replace the entire section marker block in global prompt
            pattern = f'<!-- SECTION:{section_name} -->.*?<!-- /SECTION:{section_name} -->'
            replacement = f'<!-- SECTION:{section_name} -->\n{program_content}\n<!-- /SECTION:{section_name} -->'
            result = re.sub(pattern, replacement, result, flags=re.DOTALL)
        
        # Inject dynamic content
        if ontology:
            ontology_md = self.generate_ontology_section(ontology)
            result = result.replace("{{ONTOLOGY}}", ontology_md)
        
        # Append unmarked modernisation program-specific content
        if program_prompt:
            # Remove all section markers from modernisation program prompt to get unmarked content
            unmarked_program = program_prompt
            for section_name in program_sections:
                pattern = f'<!-- SECTION:{section_name} -->.*?<!-- /SECTION:{section_name} -->'
                unmarked_program = re.sub(pattern, '', unmarked_program, flags=re.DOTALL)
            
            unmarked_program = unmarked_program.strip()
            if unmarked_program:
                result = f"{result}\n\n---\n\n## Modernisation Program-Specific Instructions\n\n{unmarked_program}"
        
        return result
    
    def _get_ontology_from_registry(self, modernisation_program_id: str) -> Optional[OntologyConfig]:
        """
        Get ontology from tool registry (already discovered).
        
        Args:
            modernisation_program_id: Modernisation program identifier
            
        Returns:
            OntologyConfig if available, None otherwise
        """
        if not self.tool_registry:
            return None
        
        # Access the internal ontology cache from tool registry
        # The ontology was discovered when tools were loaded
        tools = self.tool_registry.get_tools_for_modernisation_program(modernisation_program_id)
        if not tools:
            return None
        
        # Get any tool instance and access its ontology
        # All tools for a modernisation program share the same ontology
        tool = next(iter(tools.values()))
        return getattr(tool, 'ontology', None)
    
    def clear_cache(self) -> None:
        """Clear the prompt cache."""
        self._prompt_cache.clear()

