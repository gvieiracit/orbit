"""
Callback handlers for LLM agent execution.
"""

import logging
from typing import Any, Dict, List, Optional
from rich.console import Console

logger = logging.getLogger(__name__)
console = Console()


class OrbitAgentCallback:
    """
    Callback handler to display agent thinking process.
    """
    
    def __init__(self, verbose: bool = False):
        """
        Initialize callback handler.
        
        Args:
            verbose: Whether to show detailed execution info
        """
        self.verbose = verbose
        self.step_count = 0
        self.tool_calls = []
    
    def on_agent_action(self, tool: str, tool_input: Dict[str, Any], log: str = ""):
        """
        Called when agent decides to use a tool.
        
        Args:
            tool: Tool name
            tool_input: Tool input parameters
            log: Agent's reasoning/thought process
        """
        self.step_count += 1
        self.tool_calls.append({"tool": tool, "input": tool_input})
        
        if self.verbose:
            console.print(f"\n[dim]Step {self.step_count}:[/dim]", end=" ")
        
        # Show what the agent is doing
        if tool == "graph_retrieval":
            query_type = tool_input.get("query_type", "find_nodes")
            node_label = tool_input.get("node_label", "")
            limit = tool_input.get("limit", "")
            
            if query_type == "find_nodes":
                console.print(f"[cyan]Searching for {limit or 'all'} {node_label} nodes...[/cyan]")
            elif query_type == "get_node":
                console.print(f"[cyan]Getting {node_label} node details...[/cyan]")
            elif query_type == "find_relationships":
                console.print(f"[cyan]Finding relationships from {node_label}...[/cyan]")
            else:
                console.print(f"[cyan]Querying graph ({query_type})...[/cyan]")
                
        elif tool == "lineage_explorer":
            direction = tool_input.get("direction", "both")
            node_id = tool_input.get("node_id", "")[:20]
            console.print(f"[magenta]Exploring {direction} lineage from {node_id}...[/magenta]")
            
        elif tool == "usage_statistics":
            query_type = tool_input.get("query_type", "")
            console.print(f"[yellow]Getting usage statistics ({query_type})...[/yellow]")
            
        elif tool == "graph_processor":
            console.print(f"[green]Processing text to update graph...[/green]")
            
        else:
            console.print(f"[blue]Using tool: {tool}[/blue]")
    
    def on_agent_finish(self, output: str):
        """
        Called when agent finishes successfully.
        
        Args:
            output: Final output
        """
        if self.verbose:
            console.print(f"\n[dim]Completed in {self.step_count} steps[/dim]\n")
    
    def on_tool_end(self, tool: str, output: Any):
        """
        Called when a tool returns a result.
        
        Args:
            tool: Tool name
            output: Tool output
        """
        if self.verbose:
            # Show brief result info
            if isinstance(output, dict):
                if "nodes" in output:
                    count = len(output["nodes"])
                    console.print(f"[dim]  → Found {count} nodes[/dim]")
                elif "relationships" in output:
                    count = len(output["relationships"])
                    console.print(f"[dim]  → Found {count} relationships[/dim]")
                elif "lineage" in output:
                    console.print(f"[dim]  → Retrieved lineage data[/dim]")
            elif isinstance(output, str) and len(output) > 0:
                preview = output[:80] + "..." if len(output) > 80 else output
                console.print(f"[dim]  → {preview}[/dim]")
    
    def on_error(self, error: Exception):
        """
        Called when an error occurs.
        
        Args:
            error: Exception that occurred
        """
        console.print(f"[red]Error: {error}[/red]")
    
    def get_summary(self) -> Dict[str, Any]:
        """
        Get execution summary.
        
        Returns:
            Dictionary with execution statistics
        """
        return {
            "total_steps": self.step_count,
            "tools_used": [call["tool"] for call in self.tool_calls],
            "unique_tools": list(set(call["tool"] for call in self.tool_calls))
        }

