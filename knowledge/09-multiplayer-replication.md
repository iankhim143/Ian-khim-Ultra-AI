---
title: Multiplayer Replication and StreamingEnabled
domain: multiplayer
tags: StreamingEnabled, Attributes, CollectionService, replication, WaitForChild, ChildAdded, bandwidth, multiplayer
summary: Designing multiplayer Roblox games around StreamingEnabled, Attributes, delta state updates, and bandwidth discipline.
---

# Multiplayer Replication and StreamingEnabled

Roblox replicates `Workspace`, `ReplicatedStorage`, and `Player` state over the network to every connected client. Respecting streaming and minimizing payload sizes keeps multiplayer responsive on mobile and lower-end PCs.

## Working Safely with `StreamingEnabled`

- With `Workspace.StreamingEnabled = true`, distant parts may not exist on a client yet — or may stream out later.
- Never index `workspace.Map.ShopTrigger` directly inside a `LocalScript` without nil guards or `WaitForChild(name, timeout)`.
- Use `CollectionService:GetInstanceAddedSignal` / `GetInstanceRemovedSignal` so client effects attach when streamed models enter and clean up cleanly when they stream out.
- Use `Model.ModelStreamingMode = Enum.ModelStreamingMode.Atomic` only on small interactive assemblies whose children must always arrive together.

## Lightweight State Synchronization

- **Attributes over ValueObjects**: Prefer `instance:SetAttribute("Health", 100)` + `GetAttributeChangedSignal("Health")` instead of spawning dozens of `IntValue` / `StringValue` objects.
- **Send deltas, not full tables**: Broadcast only changed fields (e.g., `{ Coins = 150 }`) rather than resending an entire 200-item inventory on every pickup.
- **Throttle continuous visuals**: Batch or rate-limit high-frequency updates and use `UnreliableRemoteEvent` strictly for non-critical cosmetic state.
- **Never trust client timestamps or states**: Server assigns authoritative round phase, timer end timestamp (`workspace:GetServerTimeNow() + duration`), and clients render the countdown locally.
