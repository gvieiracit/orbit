"""
Command-line interface for Orbit.
"""

import sys
import logging
from pathlib import Path

import click
from rich.console import Console
from rich.table import Table
from rich.live import Live
from rich.spinner import Spinner
from dotenv import load_dotenv

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from core.config.loader import ConfigLoader
from core.config.config import Config
from core.llm.client import LLMClient
from core.llm.query_handler import QueryHandler
from core.llm.prompts import PromptManager
from core.llm.conversation import ConversationManager
from core.tools.registry import ToolRegistry


# Load environment variables
load_dotenv()

# Initialize console for rich output
console = Console()


class OrbitCLI:
    """Orbit CLI application."""
    
    def __init__(self):
        """Initialize CLI application."""
        self.config_loader = None
        self.config = None
        self.llm_client = None
        self.tool_registry = None
        self.prompt_manager = None
        self.conversation_manager = None
        self.query_handler = None
        
    def initialize(self, verbose: bool = False):
        """
        Initialize Orbit components.
        
        Args:
            verbose: Enable verbose logging (overrides config)
        """
        # Load config first to get log level
        self.config_loader = ConfigLoader()
        self.config = self.config_loader.load_and_validate(
            "config.yml",
            Config
        )
        
        # Configure logging based on config (or verbose flag)
        if verbose:
            log_level = logging.DEBUG
        else:
            log_level = getattr(logging, self.config.logging.level)
        
        logging.basicConfig(
            level=log_level,
            format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
        )
        
        try:
            # Initialize LLM client
            self.llm_client = LLMClient(self.config)
            self.llm_client.initialize()
            
            # Initialize tool registry
            self.tool_registry = ToolRegistry(self.config_loader)
            self.tool_registry.discover_and_load(self.config)
            
            # Initialize other components
            self.prompt_manager = PromptManager(self.config_loader, self.tool_registry)
            self.conversation_manager = ConversationManager()
            
            self.query_handler = QueryHandler(
                self.llm_client,
                self.tool_registry,
                self.prompt_manager,
                self.conversation_manager
            )
            
            # Display beautiful initialization screen
            self._display_initialization_screen()
            
        except Exception as e:
            console.print(f"[bold red]Initialisation failed: {e}[/bold red]")
            sys.exit(1)
    
    def _display_initialization_screen(self):
        """Display the beautiful initialization screen with all configuration details."""
        from pathlib import Path
        from core.config.graph_config import GraphConfig
        
        console.print()
        
        # ASCII Art Header - Clearer ORBIT design
        console.print("[bold cyan]  ██████  ██████  ██████  ██ ████████[/bold cyan]")
        console.print("[bold cyan] ██    ██ ██   ██ ██   ██ ██    ██   [/bold cyan]")
        console.print("[bold cyan] ██    ██ ██████  ██████  ██    ██   [/bold cyan]")
        console.print("[bold cyan] ██    ██ ██   ██ ██   ██ ██    ██   [/bold cyan]")
        console.print("[bold cyan]  ██████  ██   ██ ██████  ██    ██   [/bold cyan]")
        console.print()
        
        # Tagline
        console.print("[dim]The brain for your legacy decommission programme[/dim]\n")
        
        # Separator
        console.print("[cyan]" + "─" * 80 + "[/cyan]")
        

     
        # Configuration section - simplified
        console.print("\n[bold]Configuration:[/bold]")
        console.print(f"  [dim]LLM Provider:[/dim]  {self.config.llm.provider}")
        console.print(f"  [dim]Model:[/dim]         {self.config.llm.model}")
        if self.config.llm.base_url:
            console.print(f"  [dim]URL:[/dim]           {self.config.llm.base_url}")
        
        # Core Tools section - outside systems
        modernisation_programs_summary = self.tool_registry.get_modernisation_programs_summary()
        if modernisation_programs_summary['modernisation_programs']:
            # Get core tools from first system (they're the same across all systems)
            core_tools = [tool['name'] for tool in modernisation_programs_summary['modernisation_programs'][0]['core_tools']]
            if core_tools:
                console.print("\n[bold]Core Tools:[/bold]")
                console.print(f"  [blue]{', '.join(core_tools)}[/blue]")
        
        # Systems section
        console.print(f"\n[bold]Modernisation Programs:[/bold] [dim]({modernisation_programs_summary['total_modernisation_programs']} enabled)[/dim]")
        
        for program_info in modernisation_programs_summary['modernisation_programs']:
            modernisation_program_id = program_info['id']
            console.print(f"\n  [bold green]▸ {modernisation_program_id}[/bold green]")
            
            # Load graph config for this system
            try:
                enabled_modernisation_programs = self.config.get_enabled_modernisation_programs()
                program_def = next((s for s in enabled_modernisation_programs if s.id == modernisation_program_id), None)
                
                if program_def:
                    graph_config_path = Path(program_def.path) / "config.yml"
                    graph_config = self.config_loader.load_and_validate(
                        graph_config_path,
                        GraphConfig
                    )
                    
                    # Display graph database info
                    console.print(f"    [dim]Graph URI:[/dim]      {graph_config.uri}")
                    console.print(f"    [dim]Database:[/dim]       {graph_config.database}")
            except Exception:
                # If graph config fails to load, skip it
                pass
            
            # Display only system-specific tools
            system_tools = [tool['name'] for tool in program_info['program_tools']]
            
            if system_tools:
                console.print(f"    [dim]Program tools:[/dim]   [green]{', '.join(system_tools)}[/green]")
        
        # Footer
        console.print("\n[cyan]" + "─" * 80 + "[/cyan]\n")


# Global CLI instance
cli_app = OrbitCLI()


@click.group()
@click.option("--verbose", "-v", is_flag=True, help="Enable verbose output")
@click.pass_context
def cli(ctx, verbose):
    """Orbit: LLM-powered Graph Intelligence for Legacy System Migration"""
    ctx.ensure_object(dict)
    ctx.obj["verbose"] = verbose


@cli.command()
@click.option("--modernisation-program", "-s", required=True, help="Modernisation Program ID (e.g., microstrategy)")
@click.pass_context
def chat(ctx, modernisation_program):
    """Start an interactive chat session with Orbit."""
    import json
    import re
    
    cli_app.initialize(ctx.obj["verbose"])
    
    console.print(f"\n[bold cyan]🤖 Orbit Interactive Chat[/bold cyan]")
    console.print(f"[dim]Modernisation program: {modernisation_program}[/dim]")
    console.print(f"[dim]Type 'exit' or 'quit' to end the session[/dim]\n")
    
    # Generate a conversation ID
    import uuid
    conversation_id = str(uuid.uuid4())[:8]
    
    while True:
        try:
            # Get user input
            question = console.input("[bold green]You:[/bold green] ")
            
            # Check for exit commands
            if question.lower() in ['exit', 'quit', 'bye', 'q']:
                console.print("\n[bold cyan]👋 Goodbye![/bold cyan]\n")
                break
            
            if not question.strip():
                continue
            
            # Show animated spinner while agent is reasoning
            reasoning_status = console.status("[dim]🧠 Reasoning...[/dim]", spinner="dots")
            reasoning_status.start()
            
            # Track execution state
            tool_calls_started = [False]
            tool_errors_occurred = [False]
            current_step_status = {}  # Track tool names to show results
            
            # Create callbacks to show agent thinking
            def on_reasoning_complete(reasoning: str):
                """Display agent's reasoning/plan."""
                reasoning_status.stop()
                # Skip showing the plan - user sees tool execution instead
                # The agent's internal reasoning is not user-friendly
                # Just show that execution has started
                if not tool_calls_started[0]:
                    console.print("\n[dim]Executing...[/dim]\n")
            
            def on_tool_start(tool_name: str, tool_input: dict, step: int):
                """Show what tool is being used with user-friendly messages."""
                # Stop spinner on first tool call if reasoning wasn't shown
                if not tool_calls_started[0]:
                    reasoning_status.stop()
                    console.print("[dim]Executing...[/dim]\n")
                    tool_calls_started[0] = True
                
                # Store step info for result display
                current_step_status[step] = {"tool": tool_name, "input": tool_input}
                
                # User-friendly messages (remove technical tool names)
                if tool_name == "graph_retrieval":
                    query_type = tool_input.get("query_type", "find_nodes")
                    node_label = tool_input.get("node_label", "")
                    properties = tool_input.get("properties", {})
                    
                    if query_type == "find_nodes" and properties:
                        # Searching for specific node
                        if "name" in properties:
                            console.print(f"[dim]{step}.[/dim] Searching for {node_label.lower()} \"{properties['name']}\"...")
                        elif "id" in properties:
                            console.print(f"[dim]{step}.[/dim] Searching for {node_label.lower()} by ID...")
                        else:
                            console.print(f"[dim]{step}.[/dim] Searching for {node_label.lower()} nodes...")
                    elif query_type == "find_nodes":
                        console.print(f"[dim]{step}.[/dim] Retrieving all {node_label.lower()} nodes...")
                    else:
                        console.print(f"[dim]{step}.[/dim] Querying graph...")
                        
                elif tool_name == "lineage_explorer":
                    direction = tool_input.get("direction", "both")
                    console.print(f"[dim]{step}.[/dim] Tracing {direction} lineage...")
                    
                elif tool_name == "usage_statistics":
                    console.print(f"[dim]{step}.[/dim] Analyzing usage statistics...")
                    
                elif tool_name == "report_dependencies":
                    report_name = tool_input.get("report_name", "")[:30]
                    report_id = tool_input.get("report_id", "")[:20]
                    identifier = report_name or report_id
                    console.print(f"[dim]{step}.[/dim] Finding dependencies for \"{identifier}\"...")
                    
                elif tool_name == "table_impact_analysis":
                    table_name = tool_input.get("table_name", "")[:30]
                    table_id = tool_input.get("table_id", "")[:20]
                    identifier = table_name or table_id
                    console.print(f"[dim]{step}.[/dim] Analyzing impact on reports, attributes, and metrics...")
                    
                elif tool_name == "find_similar_nodes":
                    search_term = tool_input.get("search_term", "")[:30]
                    console.print(f"[dim]{step}.[/dim] Searching for \"{search_term}\"...")
                    
                elif tool_name == "get_connected_nodes":
                    direction = tool_input.get("direction", "both")
                    console.print(f"[dim]{step}.[/dim] Finding connected nodes...")
                    
                elif tool_name == "get_nodes_by_property":
                    prop_name = tool_input.get("property_name", "")
                    console.print(f"[dim]{step}.[/dim] Finding nodes by {prop_name}...")
                    
                elif tool_name == "graph_processor":
                    console.print(f"[dim]{step}.[/dim] Processing graph operations...")
                    
                else:
                    console.print(f"[dim]{step}.[/dim] Executing {tool_name}...")
            
            def on_tool_end(tool_name: str, output: str):
                """Show tool result summary with counts."""
                try:
                    # Try to parse output as JSON to extract counts
                    output_data = json.loads(output) if isinstance(output, str) else output
                    
                    # Extract meaningful counts based on tool type
                    if tool_name == "graph_retrieval":
                        if isinstance(output_data, dict):
                            if "nodes" in output_data:
                                count = len(output_data["nodes"])
                                node_type = output_data.get("nodes", [{}])[0].get("label", "nodes") if count > 0 else "nodes"
                                console.print(f"   [green]✓[/green] Found {count} {node_type.lower()}")
                            elif "relationships" in output_data:
                                count = len(output_data["relationships"])
                                console.print(f"   [green]✓[/green] Found {count} relationships")
                            else:
                                console.print(f"   [green]✓[/green] Query completed")
                        else:
                            console.print(f"   [green]✓[/green] Retrieved data")
                    
                    elif tool_name == "table_impact_analysis":
                        if isinstance(output_data, dict):
                            total_reports = output_data.get("total_affected", 0)
                            affected_reports = output_data.get("affected_reports", [])
                            
                            # Count attributes and metrics
                            attr_count = 0
                            metric_count = 0
                            for report in affected_reports:
                                attr_count += len(report.get("via_attributes", []))
                                metric_count += len(report.get("via_metrics", []))
                            
                            # Get unique counts
                            unique_attrs = len(set([
                                attr["attribute"] 
                                for report in affected_reports 
                                for attr in report.get("via_attributes", [])
                            ]))
                            unique_metrics = len(set([
                                metric["metric"] 
                                for report in affected_reports 
                                for metric in report.get("via_metrics", [])
                            ]))
                            
                            parts = []
                            if total_reports > 0:
                                parts.append(f"{total_reports} report{'s' if total_reports != 1 else ''}")
                            if unique_attrs > 0:
                                parts.append(f"{unique_attrs} attribute{'s' if unique_attrs != 1 else ''}")
                            if unique_metrics > 0:
                                parts.append(f"{unique_metrics} metric{'s' if unique_metrics != 1 else ''}")
                            
                            if parts:
                                console.print(f"   [green]✓[/green] Found {', '.join(parts)}")
                            else:
                                console.print(f"   [green]✓[/green] No impacts found")
                    
                    elif tool_name == "report_dependencies":
                        if isinstance(output_data, dict):
                            deps = output_data.get("dependencies", {})
                            total = sum(len(v) if isinstance(v, list) else 1 for v in deps.values())
                            console.print(f"   [green]✓[/green] Found {total} dependencies")
                    
                    elif tool_name == "lineage_explorer":
                        if isinstance(output_data, dict):
                            nodes = output_data.get("nodes", [])
                            console.print(f"   [green]✓[/green] Traced {len(nodes)} nodes in lineage")
                    
                    else:
                        console.print(f"   [green]✓[/green] Completed")
                
                except (json.JSONDecodeError, TypeError, KeyError):
                    # If we can't parse, just show completion
                    console.print(f"   [green]✓[/green] Completed")
            
            def on_tool_error(tool_name: str, errors: list):
                """Show error recovery message."""
                tool_errors_occurred[0] = True
                console.print(f"\n[yellow]⚠️  Encountered connectivity issues but recovered[/yellow]\n")
            
            # Ask the question
            try:
                result = cli_app.query_handler.ask(
                    question=question,
                    modernisation_program_id=modernisation_program,
                    conversation_id=conversation_id,
                    on_tool_start=on_tool_start,
                    on_tool_end=on_tool_end,
                    on_tool_error=on_tool_error,
                    on_reasoning_complete=on_reasoning_complete
                )
            finally:
                # Make sure spinner is stopped
                try:
                    reasoning_status.stop()
                except:
                    pass
            
            # Display response
            console.print()
            if result["success"]:
                answer = result.get('answer', '')
                
                # Clean up the answer - remove XML-like tags and function calls
                import re
                answer = re.sub(r'<[^>]+>\s*\{[^}]*\}\s*</[^>]+>', '', answer)
                answer = re.sub(r'<[^>]+>', '', answer)
                answer = re.sub(r'</[^>]+>', '', answer)
                answer = re.sub(r'\{[\s\n]*"[^"]*":\s*"[^"]*"[^}]*\}', '', answer)
                answer = re.sub(r'\n\s*\n\s*\n+', '\n\n', answer).strip()
                
                console.print(f"[bold cyan]🤖 Orbit:[/bold cyan] {answer}\n")
                
                # Generate follow-up suggestion
                answer_text = result.get('answer', '').lower()
                question_lower = question.lower()
                
                # Determine question type and generate contextual follow-up
                suggestion = None
                
                # Impact analysis questions
                if any(word in question_lower for word in ['impact', 'affected', 'break', 'change']):
                    if any(word in answer_text for word in ['report', 'attribute', 'metric']):
                        suggestion = "Would you like me to list the reports and attributes I found?"
                
                # "How many" questions
                elif question_lower.startswith('how many'):
                    # Check if answer contains numbers
                    if re.search(r'\d+', answer_text):
                        suggestion = "Would you like to see the detailed list?"
                
                # Lineage/dependency questions
                elif any(word in question_lower for word in ['lineage', 'depend', 'use', 'trace']):
                    suggestion = "Would you like to explore any specific path?"
                
                # List questions
                elif any(word in question_lower for word in ['list', 'show', 'what are']):
                    suggestion = "Would you like more details about any of these?"
                
                # Generic aggregation answer patterns
                elif re.search(r'\d+\s+(report|table|attribute|metric|dataset)', answer_text):
                    suggestion = "Would you like to see the detailed list?"
                
                # Display follow-up suggestion
                if suggestion:
                    console.print(f"[dim]💡 {suggestion}[/dim]\n")
            else:
                console.print(f"[bold red]✗ Error:[/bold red] {result.get('error', 'Unknown error')}\n")
                
        except KeyboardInterrupt:
            console.print("\n\n[bold cyan]👋 Goodbye![/bold cyan]\n")
            break
        except EOFError:
            console.print("\n\n[bold cyan]👋 Goodbye![/bold cyan]\n")
            break


@cli.command()
@click.option("--modernisation-program", "-s", required=True, help="Modernisation Program ID (e.g., microstrategy)")
@click.option("--save", type=click.Path(), help="Save discovered ontology to YAML file")
@click.pass_context
def discover_ontology(ctx, modernisation_program, save):
    """Discover ontology from graph database."""
    cli_app.initialize(ctx.obj["verbose"])
    
    from pathlib import Path
    from core.config.graph_config import GraphConfig
    from core.graph.client import GraphClient
    from core.graph.ontology_discovery import discover_ontology as do_discover
    
    console.print(f"\n[bold]Discovering ontology for modernisation program: {modernisation_program}[/bold]\n")
    
    try:
        # Get system definition
        program_def = cli_app.config.get_modernisation_program(modernisation_program)
        
        # Load graph config
        graph_config_path = Path(program_def.path) / "config.yml"
        graph_config = cli_app.config_loader.load_and_validate(
            graph_config_path,
            GraphConfig
        )
        
        console.print(f"Connecting to graph database: {graph_config.uri}")
        
        # Create and connect graph client
        with console.status("[bold green]Discovering ontology..."):
            graph_client = GraphClient(graph_config, cli_app.config_loader)
            graph_client.connect()
            
            try:
                # Discover ontology
                ontology = do_discover(
                    graph_client,
                    modernisation_program,
                    sample_size=graph_config.ontology_sample_size
                )
                
            finally:
                graph_client.close()
        
        # Display results
        console.print(f"\n[bold green]✓ Discovery complete[/bold green]\n")
        
        console.print(f"[bold]Node Types:[/bold] {len(ontology.node_types)}")
        for node_type in ontology.node_types:
            console.print(f"  • {node_type.name} ({len(node_type.properties)} properties)")
        
        console.print(f"\n[bold]Relationship Types:[/bold] {len(ontology.relationship_types)}")
        for rel_type in ontology.relationship_types:
            console.print(
                f"  • {rel_type.name}: {rel_type.from_node} -> {rel_type.to_node}"
            )
        
        # Save to file if requested
        if save:
            import yaml
            from pathlib import Path
            
            save_path = Path(save)
            console.print(f"\n[bold]Saving ontology to:[/bold] {save_path}")
            
            try:
                # Convert ontology to dict (exclude None values)
                ontology_dict = ontology.model_dump(by_alias=True, exclude_none=True)
                
                # Ensure directory exists
                save_path.parent.mkdir(parents=True, exist_ok=True)
                
                # Write YAML file
                with open(save_path, 'w') as f:
                    yaml.dump(ontology_dict, f, default_flow_style=False, sort_keys=False)
                
                console.print(f"[bold green]✓ Saved to {save_path}[/bold green]")
            except Exception as e:
                console.print(f"[bold red]✗ Failed to save: {e}[/bold red]")
        
    except ValueError as e:
        console.print(f"[bold red]✗ Error:[/bold red] {e}")
        sys.exit(1)
    except Exception as e:
        console.print(f"[bold red]✗ Failed:[/bold red] {e}")
        sys.exit(1)


@cli.command("modernisation-programs")
@click.pass_context
def modernisation_programs(ctx):
    """List available modernisation programs."""
    cli_app.initialize(ctx.obj["verbose"])
    
    table = Table(title="Available Modernisation Programs")
    table.add_column("ID", style="cyan")
    table.add_column("Name", style="green")
    table.add_column("Status", style="yellow")
    table.add_column("Tools", style="magenta")
    
    for program in cli_app.config.modernisation_programs:
        tools = cli_app.tool_registry.get_tools_for_modernisation_program(program.id)
        status = "✓ Enabled" if program.enabled else "✗ Disabled"
        
        table.add_row(
            program.id,
            program.label,
            status,
            str(len(tools))
        )
    
    console.print(table)


@cli.command()
@click.option("--modernisation-program", "-s", required=True, help="Modernisation Program ID")
@click.pass_context
def interactive(ctx, modernisation_program):
    """Start an interactive question-answering session."""
    cli_app.initialize(ctx.obj["verbose"])
    
    import uuid
    conversation_id = str(uuid.uuid4())
    
    console.print(f"\n[bold]Interactive session for modernisation program: {modernisation_program}[/bold]")
    console.print("[dim]Type 'exit' or 'quit' to end the session[/dim]\n")
    
    while True:
        try:
            question = console.input("[bold cyan]Question:[/bold cyan] ")
            
            if question.lower() in ["exit", "quit", "q"]:
                console.print("\n[bold]Session ended[/bold]")
                break
            
            if not question.strip():
                continue
            
            with console.status("[bold green]Thinking..."):
                result = cli_app.query_handler.ask(
                    question=question,
                    modernisation_program_id=modernisation_program,
                    conversation_id=conversation_id
                )
            
            if result["success"]:
                console.print(f"\n[bold green]Answer:[/bold green]")
                console.print(result.get("answer", ""))
                console.print()
            else:
                console.print(f"[bold red]Error:[/bold red] {result.get('error')}\n")
                
        except KeyboardInterrupt:
            console.print("\n\n[bold]Session ended[/bold]")
            break
        except EOFError:
            console.print("\n\n[bold]Session ended[/bold]")
            break


if __name__ == "__main__":
    cli()

