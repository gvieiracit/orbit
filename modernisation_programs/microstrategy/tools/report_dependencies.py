"""
ReportDependenciesTool: Get all tables, attributes, metrics, facts used by a report.
"""

from typing import Any, Dict, List

from core.tools.base import OrbitTool, ToolExecutionError
from core.graph.client import GraphClient
from core.config.loader import ConfigLoader


class ReportDependenciesTool(OrbitTool):
    """
    Get complete dependencies for a MicroStrategy report.
    
    This tool uses optimized Cypher queries to find:
    - All tables used (via Attributes → Forms → Tables)
    - All tables used (via Metrics → Facts → Tables)
    - Complete dependency chain
    """
    
    def __init__(self, modernisation_program_id: str, graph_config, ontology, tool_config=None):
        super().__init__(modernisation_program_id, graph_config, ontology, tool_config)
        
        # Initialize graph client
        config_loader = ConfigLoader()
        self.graph_client = GraphClient(graph_config, config_loader)
        self.graph_client.connect()
    
    def get_specification(self) -> Dict[str, Any]:
        """Get tool specification for LLM."""
        return {
            "name": "report_dependencies",
            "description": (
                "Get ALL tables used by a MicroStrategy report. "
                "Returns COMPLETE list of tables with usage details. "
                "⚠️ ALWAYS use report_id (not report_name) when you have the ID. "
                "Result includes 'total_tables' field with the count."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "report_name": {
                        "type": "string",
                        "description": "Report name - use ONLY if you don't have the ID"
                    },
                    "report_id": {
                        "type": "string",
                        "description": "Report ID - PREFERRED. Use this when you have the ID from graph_retrieval"
                    }
                },
                "required": []
            }
        }
    
    def execute(self, **kwargs) -> Dict[str, Any]:
        """
        Execute report dependencies query.
        
        Args:
            report_name: Report name
            report_id: Report ID
            include_paths: Include full paths
            
        Returns:
            Dictionary with all dependencies
        """
        report_name = kwargs.get("report_name")
        report_id = kwargs.get("report_id")
        include_paths = kwargs.get("include_paths", False)
        
        if not report_name and not report_id:
            return {
                "success": False,
                "error": "Either report_name or report_id is required"
            }
        
        try:
            # Build match clause
            if report_id:
                match_clause = f"MATCH (r:Report {{id: $report_id}})"
                params = {"report_id": report_id}
            else:
                match_clause = f"MATCH (r:Report {{name: $report_name}})"
                params = {"report_name": report_name}
            
            # Get environment ID first
            env_query = """
            MATCH (env:Environment)
            RETURN env.id as environment_id
            LIMIT 1
            """
            env_result = self.graph_client.execute_read_transaction(env_query, {})
            environment_id = env_result[0]['environment_id'] if env_result else None
            
            if not environment_id:
                return {
                    "success": False,
                    "error": "No environment found in the graph database"
                }
            
            # Query 1: Get tables via Attributes path (with environment filter)
            query_attributes = f"""
            {match_clause}
            WHERE (r)-[:BELONGS_TO]->(:Environment {{id: $environment_id}})
            MATCH path = (r)-[:CONTAINS]->(d:Dataset)-[:HAS_ATTRIBUTE]->(a:Attribute)
                         -[:HAS_FORM]->(f:Form)-[:USES_TABLE]->(t:Table)
            RETURN 
                r.name as report_name,
                r.id as report_id,
                d.name as dataset_name,
                a.name as attribute_name,
                f.name as form_name,
                t.name as table_name,
                t.id as table_id,
                'attribute_path' as path_type
            """
            
            # Query 2: Get tables via Metrics path (with environment filter)
            query_metrics = f"""
            {match_clause}
            WHERE (r)-[:BELONGS_TO]->(:Environment {{id: $environment_id}})
            MATCH path = (r)-[:CONTAINS]->(d:Dataset)-[:HAS_METRIC]->(m:Metric)
                         -[:USES_FACT]->(fact:Fact)-[:READS_FROM]->(t:Table)
            RETURN 
                r.name as report_name,
                r.id as report_id,
                d.name as dataset_name,
                m.name as metric_name,
                fact.name as fact_name,
                t.name as table_name,
                t.id as table_id,
                'metric_path' as path_type
            """
            
            # Add environment_id to params
            params['environment_id'] = environment_id
            
            # Execute both queries
            results_attr = self.graph_client.execute_read_transaction(query_attributes, params)
            results_metrics = self.graph_client.execute_read_transaction(query_metrics, params)
            
            # Combine results
            all_results = results_attr + results_metrics
            
            if not all_results:
                return {
                    "success": True,
                    "report_name": report_name or "Unknown",
                    "report_id": report_id or "Unknown",
                    "tables": [],
                    "dependencies": {},
                    "message": "No dependencies found (report may not use any tables, or doesn't exist)"
                }
            
            # Extract unique tables
            tables = {}
            for row in all_results:
                table_id = row.get("table_id")
                if table_id not in tables:
                    tables[table_id] = {
                        "table_name": row.get("table_name"),
                        "table_id": table_id,
                        "used_by_attributes": [],
                        "used_by_metrics": []
                    }
                
                if row.get("path_type") == "attribute_path":
                    tables[table_id]["used_by_attributes"].append({
                        "attribute": row.get("attribute_name"),
                        "form": row.get("form_name"),
                        "dataset": row.get("dataset_name")
                    })
                elif row.get("path_type") == "metric_path":
                    tables[table_id]["used_by_metrics"].append({
                        "metric": row.get("metric_name"),
                        "fact": row.get("fact_name"),
                        "dataset": row.get("dataset_name")
                    })
            
            # Create human-readable summary for LLM
            table_list = list(tables.values())
            
            # Summary with simplified table list for LLM readability
            return {
                "success": True,
                "report_name": all_results[0].get("report_name"),
                "report_id": all_results[0].get("report_id"),
                "total_tables": len(tables),
                "summary": (
                    f"Report uses {len(tables)} tables total. "
                    f"{len([t for t in table_list if t['used_by_attributes']])} used via attributes, "
                    f"{len([t for t in table_list if t['used_by_metrics']])} used via metrics."
                ),
                "table_names": [t["table_name"] for t in table_list],
                "tables": table_list
            }
            
        except Exception as e:
            return {
                "success": False,
                "error": str(e)
            }

