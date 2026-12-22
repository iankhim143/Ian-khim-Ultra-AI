---
title: Luau --!strict Syntax and Modern Idioms
domain: luau
tags: luau, strict, types, generics, task, table.freeze, ModuleScript, typed
summary: Modern typed Luau conventions, --!strict mode, task library scheduling, and immutable config patterns.
---

# Luau `--!strict` Syntax and Modern Idioms

Start every new Roblox script and `ModuleScript` with `--!strict` on line 1 to catch nil dereferences, mismatched parameters, and invalid table shapes before Studio runtime.

## Type Annotations & Exports

```luau
--!strict
export type PlayerData = {
	Coins: number,
	Gems: number,
	Level: number,
	Inventory: { string },
}

export type TransactionResult = {
	Ok: boolean,
	Reason: string?,
}

local function addCoins(data: PlayerData, amount: number): TransactionResult
	if amount <= 0 or amount ~= amount then
		return { Ok = false, Reason = "Invalid amount" }
	end
	data.Coins += math.floor(amount)
	return { Ok = true, Reason = nil }
end
```

- Check `amount ~= amount` or validate finiteness (`math.abs(amount) < math.huge`) to block `NaN` and `inf` payloads.
- Narrow optional instances with explicit nil checks or `if instance and instance:IsA("BasePart") then`.
- Use `table.freeze(config)` on shared read-only configuration tables returned by `ModuleScript` files.

## Modern `task` Library

Replace deprecated globals (`wait`, `spawn`, `delay`) with the `task` library:

- `task.wait(duration)` — resumes reliably on the next `Heartbeat` cycle after `duration`.
- `task.spawn(fn, ...)` — runs a function immediately on a new coroutine.
- `task.defer(fn, ...)` — defers execution until the next resumption point (great for safe event handling).
- `task.delay(seconds, fn, ...)` — schedules execution after a delay.
- `task.cancel(thread)` — cancels a pending deferred or delayed thread during cleanup.

## ModuleScript Structure

- Return a single typed table or constructor function.
- Avoid hidden top-level yielding inside `require()`d modules; expose an explicit `Init()` / `Start()` bootstrap function instead.
- Never assume `require` order across unrelated services — initialize dependencies in a single server/client entry script.
