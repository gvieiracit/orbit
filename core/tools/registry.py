"""
Tool registry for discovering and managing system tools.
"""

import logging
from pathlib import Path
from typing import Dict, List, Optional
from pydantic import BaseModel, Field

from .base import OrbitTool
from .loader import ToolLoader, ToolLoadError
from .specification import ToolSpecificationConverter
from ..config.loader import ConfigLoader
from ..config.config import Config, ModernisationProgramDefinition
from ..config.graph_config import GraphConfig
from ..config.ontology_config import OntologyConfig
from ..graph.client import GraphClient
from ..graph.ontology_discovery import discover_ontology


logger = logging.getLogger(__name__)


class ToolDefinition(BaseModel):
    """Tool definition from tools.yml."""
    
    id: str = Field(description="Internal tool ID")
    exposed_name: str = Field(description="Name exposed to LLM")
    description: str = Field(description="Tool description")
    entrypoint: str = Field(description="Python class entrypoint")
    enabled: bool = Field(default=True, description="Whether this tool is enabled")


class ModernisationProgramToolsConfig(BaseModel):
    """Tools configuration for a modernisation program."""
    
    modernisation_program_id: str = Field(description="Modernisation program identifier")
    tools: List[ToolDefinition] = Field(default_factory=list)


class ToolRegistry:
    """
    Central registry for discovering, loading, and managing tools.
    
    The registry:
    1. Reads config to find enabled modernisation programs
    2. For each enabled modernisation program, loads modernisation_programs/<id>/tools.yml
    3. Dynamically imports and instantiates tool classes
    4. Makes tools available to the LLM agent
    """
    
    def __init__(self, config_loader: ConfigLoader):
        """
        Initialize the tool registry.
        
        Args:
            config_loader: Configuration loader
        """
        self.config_loader = config_loader
        self.tool_loader = ToolLoader()
        self.converter = ToolSpecificationConverter()
        
        # Storage for loaded tools
        self._tools_by_modernisation_program: Dict[str, Dict[str, OrbitTool]] = {}
        self._tools_by_exposed_name: Dict[str, OrbitTool] = {}
        self._generic_tools_config: Optional[ModernisationProgramToolsConfig] = None
        
    def discover_and_load(
        self,
        config: Config
    ) -> None:
        """
        Discover and load tools for all enabled modernisation programs.
        
        Args:
            config: Main configuration
        """
        enabled_modernisation_programs = config.get_enabled_modernisation_programs()
        
        logger.info(f"Discovering tools for {len(enabled_modernisation_programs)} enabled modernisation programs")
        
        # First, load generic tools for all modernisation programs
        try:
            self._load_generic_tools()
        except Exception as e:
            logger.warning(f"Failed to load generic tools: {e}")
        
        for program in enabled_modernisation_programs:
            try:
                self._load_modernisation_program_tools(program)
            except Exception as e:
                logger.error(
                    f"Failed to load tools for modernisation program '{program.id}': {e}"
                )
    
    def _load_generic_tools(self) -> None:
        """
        Load generic tools that work for all modernisation programs.
        These tools are loaded once and shared across all modernisation programs.
        """
        logger.info("Loading generic graph tools")
        
        # Load generic tools configuration
        generic_tools_path = Path("core/tools/generic_tools.yml")
        
        if not generic_tools_path.exists():
            logger.warning("Generic tools configuration not found, skipping")
            return
        
        try:
            generic_config_data = self.config_loader.load_yaml(str(generic_tools_path))
            generic_config = ModernisationProgramToolsConfig(
                modernisation_program_id="generic",
                tools=[ToolDefinition(**tool) for tool in generic_config_data.get("tools", [])]
            )
            
            # Store generic tools with a special modernisation program ID
            self._tools_by_modernisation_program["_generic"] = {}
            
            # We'll add generic tools to each modernisation program when they're requested
            logger.info(f"Loaded {len(generic_config.tools)} generic tools")
            
            # Store the generic config for later use
            self._generic_tools_config = generic_config
            
        except Exception as e:
            logger.error(f"Failed to load generic tools: {e}")
            raise
    
    def _load_modernisation_program_tools(self, program: ModernisationProgramDefinition) -> None:
        """
        Load all tools for a specific modernisation program.
        
        Args:
            program: Modernisation program definition
        """
        logger.info(f"Loading tools for modernisation program: {program.id}")
        
        # Load modernisation program configurations
        graph_config = self._load_graph_config(program)
        ontology = self._load_ontology(program)
        tools_config = self._load_tools_config(program)
        
        # Initialize storage for this modernisation program
        self._tools_by_modernisation_program[program.id] = {}
        
        # Load generic tools for this modernisation program first
        if self._generic_tools_config:
            for tool_def in self._generic_tools_config.tools:
                # Skip disabled tools
                if not tool_def.enabled:
                    logger.info(f"Skipping disabled generic tool: {tool_def.id}")
                    continue
                    
                try:
                    tool = self._load_tool(
                        program.id,
                        tool_def,
                        graph_config,
                        ontology
                    )
                    
                    # Register generic tool for this modernisation program
                    self._tools_by_modernisation_program[program.id][tool_def.exposed_name] = tool
                    
                    logger.info(
                        f"Loaded generic tool: {tool_def.exposed_name} for {program.id}"
                    )
                    
                except ToolLoadError as e:
                    logger.error(f"Failed to load generic tool '{tool_def.id}': {e}")
        
        # Load modernisation program-specific tools
        for tool_def in tools_config.tools:
            # Skip disabled tools
            if not tool_def.enabled:
                logger.info(f"Skipping disabled tool: {tool_def.id} for {program.id}")
                continue
                
            try:
                tool = self._load_tool(
                    program.id,
                    tool_def,
                    graph_config,
                    ontology
                )
                
                # Register tool
                self._tools_by_modernisation_program[program.id][tool_def.exposed_name] = tool
                self._tools_by_exposed_name[tool_def.exposed_name] = tool
                
                logger.info(
                    f"Loaded tool: {tool_def.exposed_name} "
                    f"({tool_def.id}) for {program.id}"
                )
                
            except ToolLoadError as e:
                logger.error(f"Failed to load tool '{tool_def.id}': {e}")
    
    def _load_tool(
        self,
        modernisation_program_id: str,
        tool_def: ToolDefinition,
        graph_config: GraphConfig,
        ontology: OntologyConfig
    ) -> OrbitTool:
        """
        Load a single tool.
        
        Args:
            modernisation_program_id: Modernisation program identifier
            tool_def: Tool definition
            graph_config: Graph configuration
            ontology: Ontology configuration
            
        Returns:
            Instantiated tool
        """
        # Load the tool class
        tool_class = self.tool_loader.load_tool_class(tool_def.entrypoint)
        
        # Instantiate the tool
        tool = self.tool_loader.instantiate_tool(
            tool_class,
            modernisation_program_id,
            graph_config,
            ontology
        )
        
        return tool
    
    def _load_graph_config(self, program: ModernisationProgramDefinition) -> GraphConfig:
        """Load graph configuration for a modernisation program."""
        graph_config_path = Path(program.path) / "config.yml"
        return self.config_loader.load_and_validate(
            graph_config_path,
            GraphConfig
        )
    
    def _load_ontology(self, program: ModernisationProgramDefinition) -> OntologyConfig:
        """
        Load ontology for a modernisation program via auto-discovery.
        
        Connects to the graph database and discovers the ontology by sampling nodes.
        """
        logger.info(f"Discovering ontology for modernisation program: {program.id}")
        
        try:
            # Load graph config to get connection info
            graph_config = self._load_graph_config(program)
            
            # Create graph client and connect
            graph_client = GraphClient(graph_config, self.config_loader)
            graph_client.connect()
            
            try:
                # Discover ontology from database
                ontology = discover_ontology(
                    graph_client,
                    program.id,
                    sample_size=graph_config.ontology_sample_size
                )
                
                logger.info(
                    f"Discovered ontology for {program.id}: "
                    f"{len(ontology.node_types)} node types, "
                    f"{len(ontology.relationship_types)} relationship types"
                )
                
                return ontology
                
            finally:
                # Always close connection
                graph_client.close()
                
        except Exception as e:
            logger.error(f"Failed to discover ontology for {program.id}: {e}")
            # Return empty ontology as fallback
            logger.warning(f"Using empty ontology for {program.id}")
            return OntologyConfig(
                modernisation_program_id=program.id,
                node_types=[],
                relationship_types=[]
            )
    
    def _load_tools_config(self, program: ModernisationProgramDefinition) -> ModernisationProgramToolsConfig:
        """Load tools configuration for a modernisation program from combined config.yml."""
        config_path = Path(program.path) / "config.yml"
        # Load the combined config and extract tools section
        config_data = self.config_loader.load_yaml(str(config_path))
        
        # Extract tools and modernisation_program_id from the combined config
        return ModernisationProgramToolsConfig(
            modernisation_program_id=config_data.get("modernisation_program_id", program.id),
            tools=[ToolDefinition(**tool) for tool in config_data.get("tools", [])]
        )
    
    def get_tools_for_modernisation_program(
        self,
        modernisation_program_id: str
    ) -> Dict[str, OrbitTool]:
        """
        Get all tools for a specific modernisation program.
        
        Args:
            modernisation_program_id: Modernisation program identifier
            
        Returns:
            Dictionary mapping exposed names to tools
        """
        return self._tools_by_modernisation_program.get(modernisation_program_id, {})
    
    def get_tool_by_name(self, exposed_name: str) -> Optional[OrbitTool]:
        """
        Get a tool by its exposed name.
        
        Args:
            exposed_name: Tool name exposed to LLM
            
        Returns:
            Tool instance or None if not found
        """
        return self._tools_by_exposed_name.get(exposed_name)
    
    def get_langchain_tools(
        self,
        modernisation_program_id: Optional[str] = None
    ) -> List:
        """
        Get tools in LangChain format.
        
        Args:
            modernisation_program_id: Modernisation program identifier (None for all modernisation programs)
            
        Returns:
            List of LangChain tools
        """
        langchain_tools = []
        
        if modernisation_program_id:
            tools = self.get_tools_for_modernisation_program(modernisation_program_id)
        else:
            tools = self._tools_by_exposed_name
        
        for exposed_name, orbit_tool in tools.items():
            try:
                langchain_tool = self.converter.to_langchain_tool(
                    orbit_tool,
                    exposed_name
                )
                langchain_tools.append(langchain_tool)
            except Exception as e:
                logger.error(
                    f"Failed to convert tool '{exposed_name}' to LangChain format: {e}"
                )
        
        return langchain_tools
    
    def get_all_modernisation_programs(self) -> List[str]:
        """
        Get list of all modernisation programs with loaded tools.
        
        Returns:
            List of modernisation program IDs
        """
        return list(self._tools_by_modernisation_program.keys())
    
    def get_tool_definitions_for_modernisation_program(
        self,
        modernisation_program_id: str
    ) -> List[ToolDefinition]:
        """
        Get tool definitions (metadata) for a specific modernisation program.
        Useful for generating documentation and prompts.
        
        Args:
            modernisation_program_id: Modernisation program identifier
            
        Returns:
            List of enabled tool definitions for this modernisation program
        """
        definitions = []
        
        # Add generic tools
        if self._generic_tools_config:
            for tool_def in self._generic_tools_config.tools:
                if tool_def.enabled:
                    definitions.append(tool_def)
        
        # Add modernisation program-specific tools
        try:
            program_def = None
            # Find the modernisation program definition from loaded modernisation programs
            for prog_id in self._tools_by_modernisation_program.keys():
                if prog_id == modernisation_program_id:
                    # Load the tools config to get definitions
                    from ..config.modernisation_programs_config import ModernisationProgramDefinition
                    # We need to reconstruct the path - this is a bit hacky
                    # Better to store tool definitions during loading
                    break
            
            # For now, we'll need to reload the config
            # This is inefficient but works for the refactor
            config_path = Path(f"modernisation_programs/{modernisation_program_id}/config.yml")
            if config_path.exists():
                # Load the combined config and extract tools section
                config_data = self.config_loader.load_yaml(str(config_path))
                tools_config = ModernisationProgramToolsConfig(
                    modernisation_program_id=config_data.get("modernisation_program_id", modernisation_program_id),
                    tools=[ToolDefinition(**tool) for tool in config_data.get("tools", [])]
                )
                for tool_def in tools_config.tools:
                    if tool_def.enabled:
                        definitions.append(tool_def)
        except Exception as e:
            logger.error(f"Failed to get tool definitions for {modernisation_program_id}: {e}")
        
        return definitions
    
    def get_modernisation_programs_summary(self) -> dict:
        """
        Get a summary of all loaded modernisation programs and their tools.
        
        Returns:
            Dictionary with modernisation programs and their tools (including core tools)
        """
        summary = {
            "total_modernisation_programs": len([s for s in self._tools_by_modernisation_program.keys() if s != "_generic"]),
            "modernisation_programs": []
        }
        
        for modernisation_program_id, tools in self._tools_by_modernisation_program.items():
            # Skip the internal generic tools container
            if modernisation_program_id == "_generic":
                continue
            
            # Separate core (generic) tools from modernisation program-specific tools
            core_tools = []
            program_tools = []
            
            for tool_name, tool_instance in tools.items():
                tool_info = {
                    "name": tool_name,
                    "description": getattr(tool_instance, "description", "")
                }
                
                # Check if it's a generic tool by checking if it exists in generic config
                is_core = False
                if self._generic_tools_config:
                    for generic_tool_def in self._generic_tools_config.tools:
                        if generic_tool_def.exposed_name == tool_name:
                            is_core = True
                            break
                
                if is_core:
                    core_tools.append(tool_info)
                else:
                    program_tools.append(tool_info)
            
            summary["modernisation_programs"].append({
                "id": modernisation_program_id,
                "total_tools": len(tools),
                "core_tools": core_tools,
                "program_tools": program_tools
            })
        
        return summary

