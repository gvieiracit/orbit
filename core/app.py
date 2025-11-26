"""
Main application initialization and orchestration.
"""

import logging
from typing import Optional
from dotenv import load_dotenv

from .config.loader import ConfigLoader
from .config.config import Config
from .llm.client import LLMClient
from .llm.query_handler import QueryHandler
from .llm.prompts import PromptManager
from .llm.conversation import ConversationManager
from .tools.registry import ToolRegistry


logger = logging.getLogger(__name__)


class OrbitApplication:
    """
    Main Orbit application.
    
    Handles initialization of all components and orchestration of the system.
    """
    
    def __init__(self):
        """Initialize the application."""
        self.config_loader: Optional[ConfigLoader] = None
        self.config: Optional[Config] = None
        self.llm_client: Optional[LLMClient] = None
        self.tool_registry: Optional[ToolRegistry] = None
        self.prompt_manager: Optional[PromptManager] = None
        self.conversation_manager: Optional[ConversationManager] = None
        self.query_handler: Optional[QueryHandler] = None
        
        self._initialized = False
    
    def initialize(self) -> None:
        """
        Initialize the Orbit application.
        
        This method:
        1. Loads configuration files
        2. Initializes the LLM client
        3. Discovers and loads system tools
        4. Initializes processors and handlers
        
        Raises:
            Exception: If initialization fails
        """
        if self._initialized:
            logger.warning("Application already initialized")
            return
        
        # Load environment variables
        load_dotenv()
        
        try:
            # Step 1: Load config.yml (quietly, before configuring logging)
            self.config_loader = ConfigLoader()
            self.config = self.config_loader.load_and_validate(
                "config.yml",
                Config
            )
            
            # Configure logging based on config FIRST
            self._configure_logging()
            
            # Now we can log with the correct level
            logger.info("Initializing Orbit application...")
            logger.info("Loading configuration...")
            
            enabled_modernisation_programs = self.config.get_enabled_modernisation_programs()
            logger.info(f"Found {len(enabled_modernisation_programs)} enabled modernisation programs")
            
            # Step 2: Initialize LLM client
            logger.info("Initializing LLM client...")
            self.llm_client = LLMClient(self.config)
            self.llm_client.initialize()
            
            # Step 3: Initialize tool registry and load tools
            logger.info("Loading system tools...")
            self.tool_registry = ToolRegistry(self.config_loader)
            self.tool_registry.discover_and_load(self.config)
            
            # Log summary of loaded modernisation programs and tools
            modernisation_programs_summary = self.tool_registry.get_modernisation_programs_summary()
            logger.info(
                f"Loaded tools for {modernisation_programs_summary['total_modernisation_programs']} enabled modernisation program(s)"
            )
            
            # Log detailed information about each modernisation program
            for program_info in modernisation_programs_summary['modernisation_programs']:
                logger.info(f"Modernisation program: {program_info['id']}")
                
                # Log core tools
                if program_info['core_tools']:
                    logger.info(f"  Core tools ({len(program_info['core_tools'])}):")
                    for tool in program_info['core_tools']:
                        logger.info(f"    - {tool['name']}")
                
                # Log program-specific tools
                if program_info['program_tools']:
                    logger.info(f"  Program tools ({len(program_info['program_tools'])}):")
                    for tool in program_info['program_tools']:
                        logger.info(f"    - {tool['name']}")
            
            # Step 5: Initialize prompt manager
            logger.info("Initializing prompt manager...")
            self.prompt_manager = PromptManager(self.config_loader, self.tool_registry)
            
            # Step 6: Initialize conversation manager
            self.conversation_manager = ConversationManager()
            
            # Step 7: Initialize query handler
            logger.info("Initializing query handler...")
            self.query_handler = QueryHandler(
                self.llm_client,
                self.tool_registry,
                self.prompt_manager,
                self.conversation_manager
            )
            
            self._initialized = True
            logger.info("Orbit application initialized successfully")
            
        except Exception as e:
            logger.error(f"Initialization failed: {e}")
            raise
    
    def _configure_logging(self) -> None:
        """Configure logging based on config."""
        log_config = self.config.logging
        
        # Set log level
        log_level = getattr(logging, log_config.level)
        logging.getLogger().setLevel(log_level)
        
        # Configure format
        if log_config.format == "json":
            # In production, use structured logging
            pass
        else:
            # Text format
            formatter = logging.Formatter(
                "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
            )
            for handler in logging.getLogger().handlers:
                handler.setFormatter(formatter)
    
    def shutdown(self) -> None:
        """
        Gracefully shutdown the application.
        
        This method:
        - Closes graph database connections
        - Cleans up resources
        """
        if not self._initialized:
            return
        
        logger.info("Shutting down Orbit application...")
        
        # Close graph connections for each modernisation program
        # (connections are managed per-tool, they'll close automatically)
        
        self._initialized = False
        logger.info("Shutdown complete")
    
    @property
    def is_initialized(self) -> bool:
        """Check if application is initialized."""
        return self._initialized


# Global application instance
_app: Optional[OrbitApplication] = None


def get_application() -> OrbitApplication:
    """
    Get or create the global application instance.
    
    Returns:
        OrbitApplication instance
    """
    global _app
    if _app is None:
        _app = OrbitApplication()
    return _app

