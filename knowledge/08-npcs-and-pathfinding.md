---
title: NPCs and PathfindingService
domain: npcs
tags: PathfindingService, CreatePath, ComputeAsync, Blocked, Humanoid, MoveTo, waypoint, AI, patrol
summary: Server-side NPC navigation with PathfindingService, safe blocked-path recomputation, and loop hygiene.
---

# NPCs and PathfindingService

Run NPC decision-making and `PathfindingService` queries on the server so all players see consistent enemy positions and combat outcomes.

## Safe Path Creation & Traversal

```luau
--!strict
local PathfindingService = game:GetService("PathfindingService")

local function createAgentPath(): Path
	return PathfindingService:CreatePath({
		AgentRadius = 2.0,
		AgentHeight = 5.0,
		AgentCanJump = true,
		WaypointSpacing = 4.0,
	})
end

local function computeSafePath(path: Path, origin: Vector3, target: Vector3): { PathWaypoint }?
	local ok = pcall(function()
		path:ComputeAsync(origin, target)
	end)
	if not ok or path.Status ~= Enum.PathStatus.Success then
		return nil
	end
	return path:GetWaypoints()
end
```

## Practical NPC Reliability Tips

- **Wrap `ComputeAsync` in `pcall`**: Navigation queries can occasionally throw on invalid or unloaded positions.
- **Throttle recomputation**: Recompute paths on a calm cadence (e.g., every `0.4–1.0s`) or when the target moves beyond a threshold — never every `Heartbeat`.
- **Handle `path.Blocked`**: Track the current waypoint index; if `blockedWaypointIndex >= currentIndex`, stop and recompute.
- **Respect `Enum.PathWaypointAction.Jump`**: Set `humanoid.Jump = true` before moving toward a jump waypoint.
- **Clean up connections**: Disconnect `path.Blocked`, `MoveToFinished`, and target signals when the NPC dies or despawns.
- For large hordes (50+ NPCs), skip full `Humanoid` state overhead where possible or tick distant NPCs at a slower rate (distance-based LOD).
