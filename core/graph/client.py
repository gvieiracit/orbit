"""
Neo4j graph database client with connection management.
"""

import logging
from typing import Any, Dict, List, Optional
from neo4j import GraphDatabase, Driver, Session, Result
from neo4j.exceptions import ServiceUnavailable, AuthError
from tenacity import retry, stop_after_attempt, wait_exponential

from ..config.graph_config import GraphConfig
from ..config.loader import ConfigLoader


logger = logging.getLogger(__name__)


class GraphClientError(Exception):
    """Base exception for graph client errors."""
    pass


class GraphClient:
    """
    Neo4j graph database client with connection pooling and retry logic.
    """
    
    def __init__(self, config: GraphConfig, config_loader: ConfigLoader):
        """
        Initialize the graph client.
        
        Args:
            config: Graph database configuration
            config_loader: Configuration loader for resolving environment variables
        """
        self.config = config
        self.config_loader = config_loader
        self._driver: Optional[Driver] = None
        
    def connect(self) -> None:
        """
        Establish connection to Neo4j database.
        
        Raises:
            GraphClientError: If connection fails
        """
        if self._driver is not None:
            logger.warning("Driver already connected")
            return
        
        try:
            # Resolve password from environment variable
            password = self.config_loader.resolve_env_var(self.config.password_env)
            
            # Create driver
            self._driver = GraphDatabase.driver(
                self.config.uri,
                auth=(self.config.user, password),
                max_connection_lifetime=self.config.max_connection_lifetime,
                max_connection_pool_size=self.config.max_connection_pool_size,
                connection_acquisition_timeout=self.config.connection_acquisition_timeout,
                encrypted=self.config.encrypted
            )
            
            # Verify connectivity
            self._driver.verify_connectivity()
            
            logger.info(f"Connected to Neo4j at {self.config.uri}")
            
        except AuthError as e:
            raise GraphClientError(f"Authentication failed: {e}")
        except ServiceUnavailable as e:
            raise GraphClientError(f"Neo4j service unavailable: {e}")
        except Exception as e:
            raise GraphClientError(f"Failed to connect to Neo4j: {e}")
    
    def close(self) -> None:
        """Close the database connection."""
        if self._driver is not None:
            self._driver.close()
            self._driver = None
            logger.info("Disconnected from Neo4j")
    
    def __enter__(self):
        """Context manager entry."""
        self.connect()
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit."""
        self.close()
    
    @property
    def driver(self) -> Driver:
        """
        Get the Neo4j driver.
        
        Returns:
            Neo4j driver instance
            
        Raises:
            GraphClientError: If not connected
        """
        if self._driver is None:
            raise GraphClientError("Not connected to database. Call connect() first.")
        return self._driver
    
    def get_session(self, **kwargs) -> Session:
        """
        Get a new database session.
        
        Args:
            **kwargs: Additional session parameters
            
        Returns:
            Neo4j session
        """
        return self.driver.session(database=self.config.database, **kwargs)
    
    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10)
    )
    def execute_query(
        self,
        query: str,
        parameters: Optional[Dict[str, Any]] = None,
        **kwargs
    ) -> List[Dict[str, Any]]:
        """
        Execute a Cypher query and return results.
        
        Args:
            query: Cypher query string
            parameters: Query parameters
            **kwargs: Additional session parameters
            
        Returns:
            List of result records as dictionaries
            
        Raises:
            GraphClientError: If query execution fails
        """
        if parameters is None:
            parameters = {}
        
        try:
            with self.get_session(**kwargs) as session:
                result = session.run(query, parameters)
                return [dict(record) for record in result]
        except Exception as e:
            logger.error(f"Query execution failed: {e}")
            raise GraphClientError(f"Query execution failed: {e}")
    
    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10)
    )
    def execute_write_transaction(
        self,
        query: str,
        parameters: Optional[Dict[str, Any]] = None,
        **kwargs
    ) -> List[Dict[str, Any]]:
        """
        Execute a write transaction.
        
        Args:
            query: Cypher query string
            parameters: Query parameters
            **kwargs: Additional session parameters
            
        Returns:
            List of result records as dictionaries
            
        Raises:
            GraphClientError: If transaction fails
        """
        if parameters is None:
            parameters = {}
        
        def _tx_function(tx):
            result = tx.run(query, parameters)
            return [dict(record) for record in result]
        
        try:
            with self.get_session(**kwargs) as session:
                return session.execute_write(_tx_function)
        except Exception as e:
            logger.error(f"Write transaction failed: {e}")
            raise GraphClientError(f"Write transaction failed: {e}")
    
    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10)
    )
    def execute_read_transaction(
        self,
        query: str,
        parameters: Optional[Dict[str, Any]] = None,
        **kwargs
    ) -> List[Dict[str, Any]]:
        """
        Execute a read transaction.
        
        Args:
            query: Cypher query string
            parameters: Query parameters
            **kwargs: Additional session parameters
            
        Returns:
            List of result records as dictionaries
            
        Raises:
            GraphClientError: If transaction fails
        """
        if parameters is None:
            parameters = {}
        
        def _tx_function(tx):
            result = tx.run(query, parameters)
            return [dict(record) for record in result]
        
        try:
            with self.get_session(**kwargs) as session:
                return session.execute_read(_tx_function)
        except Exception as e:
            logger.error(f"Read transaction failed: {e}")
            raise GraphClientError(f"Read transaction failed: {e}")
    
    def verify_connection(self) -> bool:
        """
        Verify database connectivity.
        
        Returns:
            True if connection is healthy
        """
        try:
            self.execute_query("RETURN 1 as test")
            return True
        except Exception as e:
            logger.error(f"Connection verification failed: {e}")
            return False

