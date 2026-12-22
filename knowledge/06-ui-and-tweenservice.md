---
title: UI Architecture and TweenService
domain: ui
tags: StarterGui, ScreenGui, PlayerGui, ResetOnSpawn, TweenService, UDim2, UIAspectRatioConstraint, UIListLayout, responsive
summary: Responsive Roblox GUI layout using Scale/constraints, safe TweenService lifecycle, and clean UI event handling.
---

# UI Architecture and TweenService

Build Roblox interfaces in `StarterGui` (or cloned by client controllers in `StarterPlayerScripts`) so UI stays responsive across desktop, tablet, and mobile viewports.

## Layout & Scaling Best Practices

- Set `ScreenGui.ResetOnSpawn = false` on persistent HUDs, shop menus, and notification overlays; otherwise controllers lose references on death.
- Prefer **Scale** (`UDim2.fromScale`) paired with `UIAspectRatioConstraint`, `UISizeConstraint`, and `UIPadding` instead of hard-coded pixel offsets.
- Use `UIListLayout`, `UIGridLayout`, and `AutomaticSize` for dynamic inventories and shop grids.
- Keep `IgnoreGuiInset` intentional so top buttons do not collide with Roblox core topbar controls.

## Smooth Animations with `TweenService`

```luau
--!strict
local TweenService = game:GetService("TweenService")

local PANEL_OPEN_INFO = TweenInfo.new(0.22, Enum.EasingStyle.Quad, Enum.EasingDirection.Out)

local function animatePanelScale(scaleObj: UIScale, targetScale: number): Tween
	local tween = TweenService:Create(scaleObj, PANEL_OPEN_INFO, { Scale = targetScale })
	tween:Play()
	return tween
end
```

- Cancel any previous active tween on the same instance/property before starting a new one so rapid button clicks do not cause jitter.
- Disconnect `Activated`, `MouseEnter`, and attribute listeners when tearing down dynamic list items (use `Clone()` templates and destroy unused clones cleanly).
- Avoid sending UI state updates directly to the server; send validated actions via `RemoteEvent` and let the server update authoritative state (attributes or remotes) that drives the UI.
