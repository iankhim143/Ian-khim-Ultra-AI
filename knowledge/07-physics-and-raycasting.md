---
title: Physics, Raycasting, and Collision Patterns
domain: physics
tags: Raycast, RaycastParams, OverlapParams, PhysicsService, CollisionGroup, SetNetworkOwner, LinearVelocity, constraints
summary: Modern workspace spatial queries, collision groups, network ownership security, and physics constraints.
---

# Physics, Raycasting, and Collision Patterns

Prefer modern `workspace` spatial query methods and constraint movers over legacy APIs (`FindPartOnRay`, `BodyVelocity`, `BodyGyro`).

## Safe Server-Side Raycasting

```luau
--!strict
local function castLineOfSight(origin: Vector3, direction: Vector3, ignoreList: { Instance }): RaycastResult?
	local params = RaycastParams.new()
	params.FilterType = Enum.RaycastFilterType.Exclude
	params.FilterDescendantsInstances = ignoreList
	params.IgnoreWater = true
	return workspace:Raycast(origin, direction, params)
end
```

- Always cap ray length (e.g., `direction.Unit * math.min(direction.Magnitude, MAX_RANGE)`) to prevent excessive checks or spoofed sniper hits.
- Use `workspace:GetPartBoundsInBox`, `GetPartBoundsInRadius`, or `GetPartsInPart` with `OverlapParams` for AoE hitboxes instead of relying purely on flaky `.Touched` events.

## Collision Groups & Network Ownership

- Register collision groups via `PhysicsService:RegisterCollisionGroup("Players")` and configure rules with `CollisionGroupSetCollidable` (e.g., players pass through each other in obbies).
- **Network ownership security**: Unanchored parts default to automatic ownership, meaning nearby clients simulate their physics. For server-authoritative projectiles, moving hazards, or puzzle objects, call `part:SetNetworkOwner(nil)` on the server so clients cannot teleport them.
- Replace deprecated `BodyVelocity`/`BodyPosition` with `LinearVelocity`, `AlignPosition`, `AlignOrientation`, and `VectorForce` attached to `Attachment` instances.
