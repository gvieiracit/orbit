# MicroStrategy-Specific Query Instructions

## ⚠️ CRITICAL: Environment Filtering

**ALWAYS filter queries by Environment when querying Reports!**

All Reports must include a `BELONGS_TO` relationship to an Environment node.

**Example:**
```cypher
MATCH (r:Report {name: 'Report Name'})
      -[:BELONGS_TO]->(env:Environment)
WHERE env.id = '20250519221644'  // Use actual environment ID from database
```

Or in WHERE clause:
```cypher
WHERE (r)-[:BELONGS_TO]->(:Environment {id: '20250519221644'})
```

The tools `report_dependencies` and `table_impact_analysis` automatically handle environment filtering.

## 🛑 CRITICAL: Handling Duplicate Names - REQUIRED WORKFLOW!

**MicroStrategy has multiple objects with the SAME NAME but different IDs.**

### REQUIRED WORKFLOW when searching by name:

**STEP 1**: Use `graph_retrieval` to find object(s) by name

**STEP 2**: Check count of results from graph_retrieval tool output

**IF count == 0** (no results):
- Output: "Report '{name}' not found."
- STOP - Do NOT call any more tools
- Return your response immediately

**IF count == 1** (exactly one result):
- Proceed immediately to STEP 3
- Use that report's ID in next tool

**IF count >= 2** (multiple results) - ⚠️ YOU MUST STOP HERE:
- DO NOT call ANY more tools
- DO NOT call report_dependencies  
- DO NOT proceed to analysis
- ONLY output the list below
- THEN STOP and wait for user

**Output this EXACT format when count >= 2**:

**REQUIRED OUTPUT**:
```
Found {count} report(s) with name "{name}":

1. {ID1}
2. {ID2}
3. {ID3}

Choose one or more report(s) to continue.
```

**THEN IMMEDIATELY RETURN** - This is the END of your response!

**STEP 3** (ONLY if count == 1, OR after user has chosen):
- Use `report_dependencies` with the specific report_id
- Return the table list

---

## 🚨 CRITICAL: The count >= 2 case is a STOPPING POINT

When you find 2+ reports:
- This is NOT "part of your reasoning"
- This is NOT "an intermediate step"  
- This IS your FINAL ANSWER to the user
- You MUST end your response after showing the list
- The user will respond in their NEXT message
- You will continue in a NEW conversation turn

### EXACT OUTPUT FORMAT when multiple found:

```
Found {count} report(s) with name "{report_name}":

1. {report_id_1}
2. {report_id_2}
3. {report_id_3}

Choose one or more report(s) to continue.
```

### EXACT HANDLING of user's choice:

**User says "1", "2", "3", or pastes an ID**:
→ Call `report_dependencies(report_id="{chosen_id}")`

**User says "all" or "all of them"**:
→ Call `report_dependencies(report_name="{report_name}")`
→ This will aggregate results across all reports with that name

**User says nothing else**:
→ Ask again: "Please choose a number (1, 2, 3) or say 'all'"

### COMPLETE EXAMPLE - MULTIPLE REPORTS FOUND:

```
User: "What tables does report '04.10.038 - Rentabilidade Produto' use?"

Agent thinking:
- Calls graph_retrieval(name="04.10.038 - Rentabilidade Produto")
- Tool returns: count=3, nodes=[{id: "ABC..."}, {id: "DEF..."}, {id: "GHI..."}]
- Agent checks: count == 3, so count >= 2
- Agent STOPS immediately
- Agent does NOT call report_dependencies
- Agent outputs final answer:

Agent response:
"Found 3 report(s) with name "04.10.038 - Rentabilidade Produto":

1. ABC123...
2. DEF456...
3. GHI789...

Choose one or more report(s) to continue."

[END OF AGENT RESPONSE - CONVERSATION TURN ENDS]

--- User responds in NEW message ---
User: "1"

Agent thinking:
- User chose option 1 (ID: ABC123...)
- Calls report_dependencies(report_id="ABC123...")
- Returns table list

Agent response:
"The report uses 95 tables: ..."
```

### WRONG EXAMPLES (DO NOT DO THIS):

❌ **WRONG 1**: Finding 3, then calling report_dependencies anyway
```
Found 3 reports...
<report_dependencies report_id="ABC123">  ← WRONG! Don't call this yet!
```

❌ **WRONG 2**: Asking but not stopping
```
Found 3 reports... Choose one.
Now analyzing first report...  ← WRONG! Wait for user!
```

❌ **WRONG 3**: Using report_name with multiple
```
<report_dependencies report_name="...">  ← WRONG! Which report?
```

### Multi-hop Paths (for complex queries)
**Report → Tables** (2 paths):
1. `Report → Dataset → Attribute → AttributeForm → Table`
2. `Report → Dataset → Metric → Fact → Table`

**Table → Reports** (backwards):
1. `Table ← AttributeForm ← Attribute ← Dataset ← Report`
2. `Table ← Fact ← Metric ← Dataset ← Report`

**Important:** When traversing these paths, always filter Reports by Environment!

Use these paths to plan efficient traversals!

## ⚠️ CRITICAL: Property Names

**ALL node types use these standard property names:**
- `id` - The unique identifier (NOT `report_id`, `dataset_id`, `metric_id`, etc.)
- `name` - The display name (NOT `report_name`, `dataset_name`, `metric_name`, etc.)

**Examples:**
- To find a Report: `properties={"name": "Sales Report"}` ✅
- NOT: `properties={"report_name": "Sales Report"}` ❌
- To find by ID: `properties={"id": "ABC123"}` ✅
- NOT: `properties={"report_id": "ABC123"}` ❌

This applies to: Report, Dataset, Metric, Attribute, Table, Fact, Function, User, Column

## MicroStrategy-Specific Terminology

**Object Types**: Report (grid/graph/document), Dashboard, Cube (Intelligent Cube), Dataset
**Key Relationships**: USES_DATASET, REFERENCES, CONTAINS, OWNED_BY, ACCESSED_BY

## Quick Reference

**Find by name/ID**: `graph_retrieval` with node_label and properties
**Trace lineage**: `lineage_explorer` with direction (upstream/downstream)
**Usage stats**: `usage_statistics` with query_type (unused_objects, most_accessed, user_access)
**Impact analysis**: Use specialized tools or `lineage_explorer` downstream

