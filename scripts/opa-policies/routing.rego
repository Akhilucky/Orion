# Obsidian — OPA Routing Policy
# Base policy that OPA evaluates for MCP routing decisions

package obsidian.routing

import rego.v1

default allow := true

# Deny if MCP trust score is below threshold
deny contains msg if {
    input.mcp.trust_score < input.constraints.min_trust
    msg := sprintf("Trust score %v below minimum %v", [input.mcp.trust_score, input.constraints.min_trust])
}

# Deny if cost exceeds ceiling
deny contains msg if {
    input.mcp.cost_per_call > input.constraints.max_cost
    msg := sprintf("Cost %v exceeds ceiling %v", [input.mcp.cost_per_call, input.constraints.max_cost])
}

# Deny if region not allowed
deny contains msg if {
    count(input.constraints.allowed_regions) > 0
    count(input.mcp.allowed_regions) > 0
    overlap := {r | some r in input.mcp.allowed_regions; r in input.constraints.allowed_regions}
    count(overlap) == 0
    msg := "No region overlap between MCP and policy"
}

# Final decision
allow if {
    count(deny) == 0
}

# Return violations list
violations := deny
