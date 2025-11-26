"""
LLM client initialization using LangChain.
"""

import logging
import os
from typing import Optional

from langchain_openai import ChatOpenAI
from langchain_anthropic import ChatAnthropic
from langchain.chat_models.base import BaseChatModel

from ..config.config import Config


logger = logging.getLogger(__name__)


class LLMClientError(Exception):
    """Raised when LLM client initialization fails."""
    pass


class LLMClient:
    """
    LLM client wrapper using LangChain abstractions.
    
    Supports multiple providers: OpenAI, Anthropic, Azure.
    """
    
    def __init__(self, config: Config):
        """
        Initialize LLM client.
        
        Args:
            config: Orbit configuration
        """
        self.config = config
        self._client: Optional[BaseChatModel] = None
    
    def initialize(self) -> BaseChatModel:
        """
        Initialize and return the LLM client.
        
        Returns:
            LangChain chat model instance
            
        Raises:
            LLMClientError: If initialization fails
        """
        if self._client is not None:
            return self._client
        
        llm_config = self.config.llm
        
        # Get API key from environment
        api_key = os.getenv(llm_config.api_key_env)
        if not api_key:
            raise LLMClientError(
                f"API key not found in environment variable: {llm_config.api_key_env}"
            )
        
        try:
            if llm_config.provider == "openai":
                self._client = self._init_openai(api_key)
            elif llm_config.provider == "anthropic":
                self._client = self._init_anthropic(api_key)
            elif llm_config.provider == "azure":
                self._client = self._init_azure(api_key)
            else:
                raise LLMClientError(f"Unknown provider: {llm_config.provider}")
            
            logger.info(
                f"Initialized LLM client: {llm_config.provider} / {llm_config.model}"
            )
            return self._client
            
        except Exception as e:
            raise LLMClientError(f"Failed to initialize LLM client: {e}")
    
    def _init_openai(self, api_key: str) -> ChatOpenAI:
        """Initialize OpenAI client."""
        kwargs = {
            "model": self.config.llm.model,
            "temperature": self.config.llm.temperature,
            "max_tokens": self.config.llm.max_tokens,
            "timeout": self.config.llm.timeout,
            "max_retries": self.config.llm.retries,
            "api_key": api_key,
            # Force use of Chat Completions API instead of Responses API
            # This is necessary for compatibility with LiteLLM proxies
            "use_responses_api": False
        }
        
        # Add base_url if configured (for LiteLLM proxy or custom endpoints)
        if self.config.llm.base_url:
            kwargs["base_url"] = self.config.llm.base_url
            logger.info(f"Using custom base URL: {self.config.llm.base_url}")
        else:
            logger.info("Using default OpenAI API endpoint")
        
        return ChatOpenAI(**kwargs)
    
    def _init_anthropic(self, api_key: str) -> ChatAnthropic:
        """Initialize Anthropic client."""
        return ChatAnthropic(
            model=self.config.llm.model,
            temperature=self.config.llm.temperature,
            max_tokens=self.config.llm.max_tokens,
            timeout=self.config.llm.timeout,
            max_retries=self.config.llm.retries,
            anthropic_api_key=api_key
        )
    
    def _init_azure(self, api_key: str) -> ChatOpenAI:
        """Initialize Azure OpenAI client."""
        # Azure requires additional configuration
        azure_endpoint = os.getenv("AZURE_OPENAI_ENDPOINT")
        azure_deployment = os.getenv("AZURE_OPENAI_DEPLOYMENT")
        
        if not azure_endpoint or not azure_deployment:
            raise LLMClientError(
                "Azure OpenAI requires AZURE_OPENAI_ENDPOINT and "
                "AZURE_OPENAI_DEPLOYMENT environment variables"
            )
        
        return ChatOpenAI(
            model=azure_deployment,
            temperature=self.config.llm.temperature,
            max_tokens=self.config.llm.max_tokens,
            timeout=self.config.llm.timeout,
            max_retries=self.config.llm.retries,
            api_key=api_key,
            azure_endpoint=azure_endpoint,
            api_version="2024-02-01"
        )
    
    @property
    def client(self) -> BaseChatModel:
        """
        Get the LLM client.
        
        Returns:
            LangChain chat model
            
        Raises:
            LLMClientError: If not initialized
        """
        if self._client is None:
            raise LLMClientError("LLM client not initialized. Call initialize() first.")
        return self._client

