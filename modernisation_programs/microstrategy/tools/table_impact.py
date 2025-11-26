"""
TableImpactTool: Find all reports affected by changes to a table.
"""

from typing import Any, Dict, List

from core.tools.base import OrbitTool, ToolExecutionError
from core.graph.client import GraphClient
from core.config.loader import ConfigLoader


class TableImpactTool(OrbitTool):
    """
    Find all reports that would be affected if a table changes.
    
    This tool uses optimized Cypher queries to find all reports that use a table,
    either directly via attributes/forms or via metrics/facts.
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
            "name": "table_impact_analysis",
            "description": (
                "Find ALL reports affected by changes to a specific table. "
                "This is the MOST EFFICIENT way to answer 'What reports will break if table X changes?'. "
                "Traces backwards from table through attributes/metrics to find all affected reports."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "table_name": {
                        "type": "string",
                        "description": "Table name (exact match)"
                    },
                    "table_id": {
                        "type": "string",
                        "description": "Table ID (use this if you know the ID)"
                    },
                    "include_details": {
                        "type": "boolean",
                        "description": "Include details about how each report uses the table (default: true)"
                    }
                },
                "required": []
            }
        }
    
    def execute(self, **kwargs) -> Dict[str, Any]:
        """
        Execute table impact analysis.
        
        Args:
            table_name: Table name
            table_id: Table ID
            include_details: Include usage details
            
        Returns:
            Dictionary with all affected reports
        """
        table_name = kwargs.get("table_name")
        table_id = kwargs.get("table_id")
        include_details = kwargs.get("include_details", True)
        
        if not table_name and not table_id:
            return {
                "success": False,
                "error": "Either table_name or table_id is required"
            }
        
        try:
            # Build match clause
            if table_id:
                match_clause = f"MATCH (t:Table {{id: $table_id}})"
                params = {"table_id": table_id}
            else:
                match_clause = f"MATCH (t:Table {{name: $table_name}})"
                params = {"table_name": table_name}
            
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
            
            # Query 1: Reports via Attributes path (with environment filter)
            query_attributes = f"""
            {match_clause}
            MATCH path = (r:Report)-[:CONTAINS]->(d:Dataset)-[:HAS_ATTRIBUTE]->(a:Attribute)
                  -[:HAS_FORM]->(f:Form)-[:USES_TABLE]->(t)
            WHERE (r)-[:BELONGS_TO]->(:Environment {{id: $environment_id}})
            RETURN DISTINCT
                r.name as report_name,
                r.id as report_id,
                d.name as dataset_name,
                a.name as attribute_name,
                f.name as form_name,
                'attribute' as usage_type
            """
            
            # Query 2: Reports via Metrics path (with environment filter)
            query_metrics = f"""
            {match_clause}
            MATCH path = (r:Report)-[:CONTAINS]->(d:Dataset)-[:HAS_METRIC]->(m:Metric)
                  -[:USES_FACT]->(fact:Fact)-[:READS_FROM]->(t)
            WHERE (r)-[:BELONGS_TO]->(:Environment {{id: $environment_id}})
            RETURN DISTINCT
                r.name as report_name,
                r.id as report_id,
                d.name as dataset_name,
                m.name as metric_name,
                fact.name as fact_name,
                'metric' as usage_type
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
                    "table_name": table_name or "Unknown",
                    "table_id": table_id or "Unknown",
                    "affected_reports": [],
                    "total_affected": 0,
                    "message": "No reports use this table (or table doesn't exist)"
                }
            
            # Group by report
            reports = {}
            for row in all_results:
                report_id = row.get("report_id")
                if report_id not in reports:
                    reports[report_id] = {
                        "report_name": row.get("report_name"),
                        "report_id": report_id,
                        "datasets": set(),
                        "via_attributes": [],
                        "via_metrics": []
                    }
                
                reports[report_id]["datasets"].add(row.get("dataset_name"))
                
                if row.get("usage_type") == "attribute":
                    reports[report_id]["via_attributes"].append({
                        "attribute": row.get("attribute_name"),
                        "form": row.get("form_name"),
                        "dataset": row.get("dataset_name")
                    })
                elif row.get("usage_type") == "metric":
                    reports[report_id]["via_metrics"].append({
                        "metric": row.get("metric_name"),
                        "fact": row.get("fact_name"),
                        "dataset": row.get("dataset_name")
                    })
            
            # Convert sets to lists for JSON serialization
            for report in reports.values():
                report["datasets"] = list(report["datasets"])
            
            return {
                "success": True,
                "table_name": table_name or params.get("table_id"),
                "table_id": table_id,
                "total_affected": len(reports),
                "affected_reports": list(reports.values()),
                "summary": {
                    "reports_using_via_attributes": len([r for r in reports.values() if r["via_attributes"]]),
                    "reports_using_via_metrics": len([r for r in reports.values() if r["via_metrics"]]),
                    "unique_datasets": len(set([ds for r in reports.values() for ds in r["datasets"]]))
                }
            }
            
        except Exception as e:
            return {
                "success": False,
                "error": str(e)
            }

