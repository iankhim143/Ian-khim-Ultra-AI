---
title: Core Roblox Services Reference
domain: services
tags: Players, ReplicatedStorage, ServerScriptService, ServerStorage, RunService, CollectionService, TweenService, UserInputService, PathfindingService, Workspace, HttpService
summary: Overview of essential Roblox Studio services, execution context (server vs client), and safe access patterns.
---

# Core Roblox Services Reference

Always acquire services with `game:GetService("ServiceName")` at the top of a script instead of indexing `game.ServiceName` directly.

## Container Services

- **`Workspace`**: Holds rendered 3D world geometry, characters, terrain, and physics objects. Use `workspace:Raycast(...)` and `workspace:GetPartBoundsInBox(...)` for spatial queries.
- **`ReplicatedStorage`**: Shared container visible to both server and clients. Store `RemoteEvent`, `RemoteFunction`, shared `ModuleScript` configs, and client-clonable visual assets here. Never store server secrets or anti-cheat logic here.
- **`ServerScriptService`**: Server-only execution container for `Script` and server `ModuleScript` files. Contents are never replicated to clients.
- **`ServerStorage`**: Server-only asset and data module storage. Store map templates, enemy rigs, loot tables, and secret server configs here.
- **`StarterPlayer.StarterPlayerScripts`**: LocalScripts cloned once per player on join (persist across respawns unless reset manually).
- **`StarterGui`**: UI containers cloned into each player's `PlayerGui`. Set `ScreenGui.ResetOnSpawn = false` for persistent HUD controllers.

## Runtime & Logic Services

- **`Players`**: Manages joining/leaving (`PlayerAdded`, `PlayerRemoving`), `Players:GetPlayers()`, and `Players:GetPlayerFromCharacter(model)`. Always iterate existing players in case someone joined before your listener connected.
- **`RunService`**: Use `RunService:IsServer()`, `RunService:IsClient()`, and `RunService:IsStudio()` for context checks. Prefer `Heartbeat` for server simulation steps and `RenderStepped` (client only) strictly for camera/visual updates.
- **`CollectionService`**: Tag-based component pattern (`GetTagged`, `GetInstanceAddedSignal`, `GetInstanceRemovedSignal`). Ideal for interactive doors, checkpoints, hazards, and NPCs without fragile parent paths.
- **`TweenService`**: Smooth property interpolation via `TweenService:Create(instance, tweenInfo, goal)`. Cancel or destroy completed tweens in dynamic UI/world objects.
- **`UserInputService` & `ContextActionService`**: Client-only input handling. Always ignore gameplay hotkeys when `gameProcessedEvent` is `true` (e.g., player typing in chat).
- **`PathfindingService`**: Server-side navigation mesh path computation (`CreatePath`, `ComputeAsync`).
- **`HttpService`**: Server-only JSON encoding/decoding (`JSONEncode`, `JSONDecode`), GUID generation (`GenerateGUID(false)`), and external HTTP requests (when enabled in Experience Settings).
