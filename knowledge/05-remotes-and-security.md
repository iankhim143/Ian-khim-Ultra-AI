---
title: RemoteEvents, RemoteFunctions, and Network Security
domain: remotes
tags: RemoteEvent, RemoteFunction, UnreliableRemoteEvent, OnServerEvent, InvokeServer, InvokeClient, validation, cooldown
summary: Server-authoritative remote contract design, runtime payload validation, rate limiting, and why to avoid InvokeClient.
---

# RemoteEvents, RemoteFunctions, and Network Security

Every `RemoteEvent` and `RemoteFunction` exposed in `ReplicatedStorage` can be invoked directly by an exploiter with arbitrary arguments, missing values, spoofed types, `NaN`, or huge tables at high frequency.

## Remote Type Selection

- **`RemoteEvent`**: Default choice for fire-and-forget gameplay requests and server-to-client state updates.
- **`RemoteFunction`**: Use sparingly when the client genuinely needs an immediate synchronous result (e.g., `RequestPurchase(itemId)` returning `{ ok, reason }`).
- **`UnreliableRemoteEvent`**: High-frequency cosmetic/ephemeral data where occasional dropped packets are fine (e.g., hit sparks, aim preview, non-authoritative visual FX). Never use for economy, inventory, or state transitions.
- **Avoid `RemoteFunction:InvokeClient`**: A malicious or frozen client can yield forever or throw errors that stall the calling server thread. Prefer one-way `RemoteEvent:FireClient` with server-side timeouts instead.

## Mandatory Server Validation Checklist

1. **Type-check every argument**: Verify `typeof(arg) == "string"`, `"number"`, etc.
2. **Range and finiteness check numbers**: Reject `x ~= x` (`NaN`), `math.abs(x) == math.huge`, negative prices/quantities, and oversized integers.
3. **Bounds-check strings and tables**: Cap string length (`#text <= 128`) and table element count to stop memory/log abuse.
4. **Never accept prices, damage, or rewards from the client**: Client sends *intent* (`itemId: string`); server looks up price/damage from `ServerStorage` or immutable shared config.
5. **Enforce per-player cooldowns / rate limits**: Track `os.clock()` timestamps per player per remote and clean them up on `PlayerRemoving`.
6. **Verify world/state preconditions**: Check player is alive, in the active round, within interaction distance, and owns the required tool/currency.

```luau
--!strict
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local PurchaseRemote = ReplicatedStorage.Remotes:WaitForChild("RequestPurchase") :: RemoteEvent
local lastRequest: { [Player]: number } = {}
local COOLDOWN_SECONDS = 0.4

Players.PlayerRemoving:Connect(function(player: Player)
	lastRequest[player] = nil
end)

PurchaseRemote.OnServerEvent:Connect(function(player: Player, itemId: unknown)
	if typeof(itemId) ~= "string" or #itemId == 0 or #itemId > 64 then
		return
	end
	local now = os.clock()
	if now - (lastRequest[player] or 0) < COOLDOWN_SECONDS then
		return
	end
	lastRequest[player] = now
	-- Look up authoritative price and validate balance server-side.
end)
```
