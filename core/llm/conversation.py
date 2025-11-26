"""
Conversation history and context management.
"""

import logging
from typing import List, Dict, Any, Optional
from datetime import datetime

from langchain_core.messages import HumanMessage, AIMessage, SystemMessage


logger = logging.getLogger(__name__)


class ConversationManager:
    """
    Manages conversation history and context for multi-turn interactions.
    """
    
    def __init__(self, max_history: int = 10):
        """
        Initialize conversation manager.
        
        Args:
            max_history: Maximum number of turns to keep in history
        """
        self.max_history = max_history
        self.conversations: Dict[str, List[Dict[str, Any]]] = {}
    
    def add_message(
        self,
        conversation_id: str,
        role: str,
        content: str,
        metadata: Optional[Dict[str, Any]] = None
    ) -> None:
        """
        Add a message to conversation history.
        
        Args:
            conversation_id: Unique conversation identifier
            role: Message role (human, ai, system)
            content: Message content
            metadata: Optional metadata
        """
        if conversation_id not in self.conversations:
            self.conversations[conversation_id] = []
        
        message = {
            "role": role,
            "content": content,
            "timestamp": datetime.utcnow().isoformat(),
            "metadata": metadata or {}
        }
        
        self.conversations[conversation_id].append(message)
        
        # Trim history if needed
        if len(self.conversations[conversation_id]) > self.max_history * 2:
            # Keep system messages and recent messages
            system_messages = [
                m for m in self.conversations[conversation_id]
                if m["role"] == "system"
            ]
            recent_messages = self.conversations[conversation_id][-(self.max_history * 2):]
            self.conversations[conversation_id] = system_messages + recent_messages
    
    def get_history(
        self,
        conversation_id: str,
        as_langchain_messages: bool = False
    ) -> List:
        """
        Get conversation history.
        
        Args:
            conversation_id: Unique conversation identifier
            as_langchain_messages: Whether to return LangChain message objects
            
        Returns:
            List of messages
        """
        if conversation_id not in self.conversations:
            return []
        
        messages = self.conversations[conversation_id]
        
        if not as_langchain_messages:
            return messages
        
        # Convert to LangChain message objects
        langchain_messages = []
        for msg in messages:
            role = msg["role"]
            content = msg["content"]
            
            if role == "human":
                langchain_messages.append(HumanMessage(content=content))
            elif role == "ai":
                langchain_messages.append(AIMessage(content=content))
            elif role == "system":
                langchain_messages.append(SystemMessage(content=content))
        
        return langchain_messages
    
    def clear_conversation(self, conversation_id: str) -> None:
        """
        Clear conversation history.
        
        Args:
            conversation_id: Unique conversation identifier
        """
        if conversation_id in self.conversations:
            del self.conversations[conversation_id]
    
    def get_all_conversations(self) -> List[str]:
        """
        Get list of all active conversation IDs.
        
        Returns:
            List of conversation IDs
        """
        return list(self.conversations.keys())
    
    def get_conversation_summary(self, conversation_id: str) -> Dict[str, Any]:
        """
        Get summary of a conversation.
        
        Args:
            conversation_id: Unique conversation identifier
            
        Returns:
            Dictionary with conversation summary
        """
        if conversation_id not in self.conversations:
            return {
                "exists": False
            }
        
        messages = self.conversations[conversation_id]
        
        return {
            "exists": True,
            "message_count": len(messages),
            "first_message": messages[0]["timestamp"] if messages else None,
            "last_message": messages[-1]["timestamp"] if messages else None,
            "human_messages": len([m for m in messages if m["role"] == "human"]),
            "ai_messages": len([m for m in messages if m["role"] == "ai"])
        }

