---
title: Roblox Performance Optimization and Memory Hygiene
domain: performance
tags: performance, optimization, memory, leak, heartbeat, GetDescendants, pooling, Janitor, Maid, GC, FPS
summary: Reducing frame time, garbage collection churn, event leaks, and replication cost in Roblox experiences.
---

# Roblox Performance Optimization and Memory Hygiene

Optimize hot paths, memory lifetime, and network traffic before reaching for micro-optimizations. Measure with the Roblox MicroProfiler (`Ctrl+F6`) and Developer Console (`F9`) in Studio.

## Common Hot-Path Fixes

- **Avoid `GetDescendants()` in loops**: Cache tagged instances once using `CollectionService` (`GetTagged` + Added/Removed signals) instead of scanning the entire `Workspace` every tick.
- **Prefer event-driven updates over polling**: React to `Changed`, `GetAttributeChangedSignal`, or `Heartbeat` timers rather than tight `while task.wait() do` loops per object.
- **Eliminate per-frame instance churn**: Pool frequently spawned VFX parts, projectiles, and damage popups instead of creating and destroying hundreds of Instances per second.
- **Anchor static geometry & disable unused queries**: Set `CanCollide = false`, `CanTouch = false`, and `CanQuery = false` on pure decorative meshes and VFX parts.
- **Batch physics & avoid excessive constraints**: Keep welded props clean and disable shadows (`CastShadow = false`) on tiny clutter parts.

## Connection & Memory Leak Prevention

Every `RBXScriptConnection` held inside an active object or capturing an `Instance` keeps references alive until disconnected or the instance is `:Destroy()`ed.

```luau
--!strict
export type CleanupTask = RBXScriptConnection | Instance | (() -> ())

local function cleanupAll(tasks: { CleanupTask })
	for i = #tasks, 1, -1 do
		local item = tasks[i]
		tasks[i] = nil
		if typeof(item) == "RBXScriptConnection" then
			item:Disconnect()
		elseif typeof(item) == "Instance" then
			item:Destroy()
		elseif typeof(item) == "function" then
			item()
		end
	end
end
```

- Clean up per-player caches (`cooldowns[player] = nil`, `sessions[player] = nil`) on `Players.PlayerRemoving`.
- For heavy pure-math server modules (noise generation, spatial grids), consider `--!native` selectively after benchmarking in Studio.
