---
title: Server-Client Architecture and Folder Topology
domain: architecture
tags: server, client, replication, ModuleScript, LocalScript, Script, WaitForChild, topology
summary: Modular Roblox Studio folder layout separating Server, Client, and Shared boundaries cleanly.
---

# Server-Client Architecture and Folder Topology

Never place an entire Roblox game inside a single script. Separate responsibilities across Roblox Studio execution boundaries:

```text
ReplicatedStorage/
├── Remotes/               # RemoteEvent, RemoteFunction, UnreliableRemoteEvent
└── Shared/                # Shared --!strict types, configs, pure math/format helpers
ServerScriptService/
├── Main.server.luau       # Single deterministic server bootstrap (Init -> Start)
├── Services/              # RoundService, CombatService, EconomyService, ShopService
└── DataStore/             # DataService (load/save/retry/BindToClose)
ServerStorage/
└── Templates/             # Maps, enemy rigs, tool prefabs, secret server tables
StarterPlayer/
└── StarterPlayerScripts/
    ├── Main.client.luau   # Single client bootstrap
    └── Controllers/       # InputController, CameraController, EffectsController
StarterGui/
└── Controllers/           # HUDController, ShopUIController (ResetOnSpawn = false)
```

## Authority Rules

- **Server (`Script` in `ServerScriptService`)**: Owns currency, inventory, health/damage, cooldown truth, round timers, matchmaking, loot drops, and DataStore persistence.
- **Client (`LocalScript` in `StarterPlayerScripts` / `StarterGui`)**: Owns input reading, camera feel, UI rendering, local audio/VFX, and sending *intent requests* to the server.
- **Shared (`ModuleScript` in `ReplicatedStorage.Shared`)**: Pure deterministic logic and immutable constants (`table.freeze`). Never put secrets, drop weights that must stay hidden, or admin lists here.

## Safe Replication Startup

- Clients load incrementally; always use `WaitForChild("Name", timeout)` when accessing `ReplicatedStorage` remotes or `PlayerGui` elements from a `LocalScript`.
- On the server, prefer direct creation of `Remotes` during bootstrap *before* players trigger client requests, or ensure one dedicated `RemoteRegistry` creates missing remotes synchronously on startup.
- Handle players already present when connecting `Players.PlayerAdded`:

```luau
--!strict
local Players = game:GetService("Players")

local function onPlayerAdded(player: Player)
	-- Initialize player state here
end

for _, player in Players:GetPlayers() do
	task.spawn(onPlayerAdded, player)
end
Players.PlayerAdded:Connect(onPlayerAdded)
```
