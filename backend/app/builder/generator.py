"""Deterministic modular Roblox game blueprint and strict Luau script generator.

Produces organized multi-file Roblox architectures across ServerScriptService,
ReplicatedStorage, ServerStorage, StarterPlayerScripts, StarterGui, and docs/
instead of putting an entire game into one script. All generated Luau code uses
`--!strict`, modern `task` scheduling, server-authoritative validation, and is
explicitly labeled unverified until tested in Roblox Studio.
"""

from dataclasses import dataclass
import json
import re

from app.schemas.builder import (
    DataStoreFieldResponse,
    DataStoreSpecResponse,
    DependencyEdgeResponse,
    GameBuildRequest,
    GameDesignDocResponse,
    GameGenre,
    GeneratedFileResponse,
    GenreTemplateResponse,
    RemoteSpecResponse,
)


@dataclass(frozen=True)
class GenreTemplate:
    id: GameGenre
    label: str
    description: str
    core_loop: tuple[str, ...]
    mechanics: tuple[str, ...]
    default_features: tuple[str, ...]
    recommended_players: int
    genre_action_name: str
    primary_currency: str
    secondary_currency: str
    gameplay_comment: str
    gameplay_reward_action: str


GENRE_TEMPLATES: dict[GameGenre, GenreTemplate] = {
    "obby": GenreTemplate(
        id="obby",
        label="Obby (Obstacle Course)",
        description="Checkpoint-driven obstacle stages with server-verified progression, cosmetics, and rebirth tiers.",
        core_loop=(
            "Spawn at the current checkpoint stage.",
            "Navigate obstacles and reach the next checkpoint trigger.",
            "Server verifies stage order and distance before advancing.",
            "Earn Coins, unlock trails/cosmetics, and prestige/rebirth at final stage.",
        ),
        mechanics=(
            "Server-verified sequential checkpoint progression",
            "Reset-to-checkpoint respawn handling",
            "Cosmetic shop using server-side catalog pricing",
            "Leaderstats stage and coin display",
        ),
        default_features=("checkpoints", "leaderstats", "cosmetic_shop", "rebirth"),
        recommended_players=16,
        genre_action_name="ClaimCheckpoint",
        primary_currency="Coins",
        secondary_currency="Gems",
        gameplay_comment="Validates sequential stage progress on the server before updating checkpoint.",
        gameplay_reward_action="checkpoint_clear",
    ),
    "simulator": GenreTemplate(
        id="simulator",
        label="Simulator",
        description="Action-collect-upgrade loop with server-enforced cooldowns, zones, and rebirth multipliers.",
        core_loop=(
            "Trigger core action (collect/train/mine) within server cooldown.",
            "Server calculates authoritative gain with upgrade multiplier.",
            "Spend currency on upgrades and unlock higher zones.",
            "Rebirth at tier milestones for permanent progression bonuses.",
        ),
        mechanics=(
            "Rate-limited primary action remote",
            "Server-side multiplier and upgrade calculation",
            "Tiered zone unlocks and rebirth progression",
            "Responsive HUD counters with delta updates",
        ),
        default_features=("upgrades", "zones", "leaderstats", "rebirth"),
        recommended_players=12,
        genre_action_name="PerformAction",
        primary_currency="Coins",
        secondary_currency="Gems",
        gameplay_comment="Applies rate-limited simulator action gain using authoritative upgrade multipliers.",
        gameplay_reward_action="primary_action",
    ),
    "tycoon": GenreTemplate(
        id="tycoon",
        label="Tycoon",
        description="Plot ownership, income generation, server-validated button purchases, and saved base unlocks.",
        core_loop=(
            "Claim an available plot assigned exclusively by the server.",
            "Generate passive cash over server-ticked intervals.",
            "Purchase buttons whose costs are looked up solely on the server.",
            "Save unlocked upgrades and prestige for faster builds.",
        ),
        mechanics=(
            "Single-owner plot assignment and cleanup on leave",
            "Authoritative passive cash generator",
            "Server-validated build/upgrade unlocks",
            "Persistent unlock ID list in DataStore",
        ),
        default_features=("plots", "passive_income", "upgrades", "leaderstats"),
        recommended_players=8,
        genre_action_name="CollectPlotIncome",
        primary_currency="Cash",
        secondary_currency="Gems",
        gameplay_comment="Validates plot ownership and server-ticked income balance before payout.",
        gameplay_reward_action="plot_income",
    ),
    "rpg": GenreTemplate(
        id="rpg",
        label="Action RPG",
        description="Co-op questing, server-authoritative combat rewards, leveling, and saved inventory.",
        core_loop=(
            "Accept a quest or engage an encounter in the hub/dungeon.",
            "Server resolves attack validity, cooldown, distance, and damage.",
            "Collect XP and loot drops into a server-owned inventory.",
            "Level up, equip stronger gear, and unlock harder tiers.",
        ),
        mechanics=(
            "Server-authoritative hit/distance verification",
            "XP curve and level-up stat scaling",
            "Inventory catalog IDs (no arbitrary client items)",
            "Quest completion tracking and reward claims",
        ),
        default_features=("quests", "inventory", "levels", "combat"),
        recommended_players=10,
        genre_action_name="RequestAction",
        primary_currency="Gold",
        secondary_currency="Shards",
        gameplay_comment="Validates cooldown, state, and quest progress before granting RPG rewards.",
        gameplay_reward_action="quest_step",
    ),
    "arena": GenreTemplate(
        id="arena",
        label="Multiplayer Arena",
        description="Round-based competitive matches with server timer sync, lobby/match states, and rewards.",
        core_loop=(
            "Wait in Lobby while server manages intermission countdown.",
            "Server transitions eligible players into the active Arena round.",
            "Track round objectives, eliminations, and server-side scoring.",
            "Award Coins/Wins at round end and return players to Lobby.",
        ),
        mechanics=(
            "Central round state machine (Lobby -> Active -> Results)",
            "Synchronized server end timestamps (GetServerTimeNow)",
            "Safe late-joiner handling",
            "Match win and participation reward payouts",
        ),
        default_features=("round_system", "leaderstats", "shop", "spectate"),
        recommended_players=16,
        genre_action_name="SubmitRoundAction",
        primary_currency="Coins",
        secondary_currency="Trophies",
        gameplay_comment="Validates active round participation before recording score or rewards.",
        gameplay_reward_action="round_action",
    ),
    "survival": GenreTemplate(
        id="survival",
        label="Survival Waves",
        description="Cooperative wave defense with escalating rounds, safe resource management, and team progression.",
        core_loop=(
            "Prepare defenses during brief server-timed intermission.",
            "Survive escalating waves of threats managed on the server.",
            "Collect verified wave clear rewards and upgrade gear.",
            "Record best wave milestone and restart cleanly on wipe.",
        ),
        mechanics=(
            "Wave state machine with scaling difficulty parameters",
            "Server-owned threat spawning and cleanup",
            "Resource rewards on verified wave clear",
            "Best-wave persistence via DataStore",
        ),
        default_features=("waves", "upgrades", "leaderstats", "npcs"),
        recommended_players=8,
        genre_action_name="ClaimWaveSupply",
        primary_currency="Scrap",
        secondary_currency="Gems",
        gameplay_comment="Verifies wave state and supply cooldown before issuing survival resources.",
        gameplay_reward_action="wave_supply",
    ),
    "custom": GenreTemplate(
        id="custom",
        label="Custom Roblox Experience",
        description="Clean modular Roblox scaffold ready to customize for any unique genre or hybrid loop.",
        core_loop=(
            "Join lobby and load server-reconciled player profile.",
            "Interact with core experience mechanic via validated remotes.",
            "Earn progression XP and currency from authoritative server rules.",
            "Unlock higher tiers and persist progress cleanly.",
        ),
        mechanics=(
            "Modular Service/Controller bootstrap architecture",
            "Server-authoritative RemoteEvent validation layer",
            "Configurable progression and economy catalog",
            "Optional DataStore persistence and HUD controller",
        ),
        default_features=("leaderstats", "upgrades", "shop"),
        recommended_players=12,
        genre_action_name="TriggerCoreAction",
        primary_currency="Coins",
        secondary_currency="Gems",
        gameplay_comment="Handles validated core gameplay actions strictly on the server.",
        gameplay_reward_action="core_action",
    ),
}


def list_genre_templates() -> list[GenreTemplateResponse]:
    """Return metadata for all supported Roblox game builder genre templates."""
    return [
        GenreTemplateResponse(
            id=t.id,
            label=t.label,
            description=t.description,
            default_core_loop=list(t.core_loop),
            default_features=list(t.default_features),
            recommended_players=t.recommended_players,
        )
        for t in GENRE_TEMPLATES.values()
    ]


def _safe_identifier(raw: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9]+", "_", raw.strip()).strip("_")
    return cleaned or "RobloxGame"


def _line_count(text: str) -> int:
    return len(text.splitlines())


def _build_gdd(req: GameBuildRequest, tpl: GenreTemplate) -> GameDesignDocResponse:
    active_features = list(dict.fromkeys([*tpl.default_features, *req.features]))
    progression = [
        f"Tier {i}: {tpl.primary_currency} threshold = {i * 250}, unlocks badge/stage bonus +{i * 10}%"
        for i in range(1, req.progression_tiers + 1)
    ]
    economy = [
        f"Primary Currency: {tpl.primary_currency} (server-owned; awarded for verified gameplay actions).",
        f"Secondary Currency: {tpl.secondary_currency} (reserved for milestone achievements & optional unlocks).",
        "All shop prices and reward amounts live exclusively inside ReplicatedStorage.Shared.GameConfig (frozen) and are read on the server.",
        "Zero client-supplied prices, quantities, or damage numbers are trusted.",
    ]
    ui_map = [
        "HUDController (StarterGui, ResetOnSpawn=false): displays currency, level/tier, and status banner.",
        "Action Feedback Toast: listens to StateUpdated remote for server-confirmed results.",
    ] if req.include_ui else [
        "UI generation skipped by user option; connect client controllers to StateUpdated when ready."
    ]
    if "shop" in active_features or "cosmetic_shop" in active_features:
        ui_map.append("Shop Panel: sends RequestPurchase(itemId) intent only; renders authoritative balance.")

    multiplayer_notes = [
        f"Designed for up to {req.target_players} concurrent players per server.",
        "Compatible with Workspace.StreamingEnabled via WaitForChild timeouts and server-driven attributes.",
        "Server owns timers using workspace:GetServerTimeNow() so clients stay drift-free.",
    ]
    if req.include_npcs:
        multiplayer_notes.append(
            "NPC pathfinding executes strictly on the server with pcall + throttled recomputation."
        )

    monetization_notes = (
        [
            "Optional ethical monetization only (cosmetics, VIP visual trails, convenience boosts).",
            "Handle Developer Products exclusively via MarketplaceService.ProcessReceipt on the server with idempotent receipt tracking (manual setup required in Creator Dashboard).",
        ]
        if req.monetization_enabled
        else ["Monetization disabled by request; focus on core gameplay loop and progression first."]
    )

    return GameDesignDocResponse(
        title=req.title.strip(),
        genre=req.genre,
        core_concept=req.core_concept.strip(),
        target_players=req.target_players,
        core_loop=list(tpl.core_loop),
        mechanics=list(tpl.mechanics) + ([f"Feature tag: {f}" for f in req.features] if req.features else []),
        progression=progression,
        economy=economy,
        ui_map=ui_map,
        multiplayer_notes=multiplayer_notes,
        monetization_notes=monetization_notes,
    )


def _build_remotes(tpl: GenreTemplate) -> list[RemoteSpecResponse]:
    return [
        RemoteSpecResponse(
            name=tpl.genre_action_name,
            remote_type="RemoteEvent",
            direction="client_to_server",
            payload_schema="{ actionKey: string }",
            validation_rules=[
                "typeof(actionKey) == 'string', length 1..64",
                "Per-player os.clock() cooldown check",
                "Server verifies player state / eligibility before rewarding",
            ],
            cooldown_seconds=0.5,
        ),
        RemoteSpecResponse(
            name="RequestPurchase",
            remote_type="RemoteEvent",
            direction="client_to_server",
            payload_schema="{ itemId: string }",
            validation_rules=[
                "itemId must exist in frozen GameConfig.ShopItems",
                "Server looks up authoritative cost (ignores client price)",
                "Per-player cooldown and balance check before deducting",
            ],
            cooldown_seconds=0.4,
        ),
        RemoteSpecResponse(
            name="StateUpdated",
            remote_type="RemoteEvent",
            direction="server_to_client",
            payload_schema="{ coins: number, gems: number, level: number, xp: number, note: string? }",
            validation_rules=["Server-only FireClient / FireAllClients; never trusted back from client"],
            cooldown_seconds=0.0,
        ),
        RemoteSpecResponse(
            name="GetSnapshot",
            remote_type="RemoteFunction",
            direction="client_to_server",
            payload_schema="() -> PlayerSnapshot?",
            validation_rules=[
                "Per-player cooldown check",
                "Returns sanitized copy of server-owned profile (no InvokeClient used)",
            ],
            cooldown_seconds=1.0,
        ),
    ]


def _build_datastore_spec(req: GameBuildRequest, tpl: GenreTemplate) -> DataStoreSpecResponse:
    store_name = f"{_safe_identifier(req.title)}_PlayerData_v1"
    fields = [
        DataStoreFieldResponse(name=tpl.primary_currency, luau_type="number", default_value="0", purpose="Primary gameplay currency."),
        DataStoreFieldResponse(name=tpl.secondary_currency, luau_type="number", default_value="0", purpose="Secondary milestone currency."),
        DataStoreFieldResponse(name="XP", luau_type="number", default_value="0", purpose="Progression experience points."),
        DataStoreFieldResponse(name="Level", luau_type="number", default_value="1", purpose="Current player progression level."),
        DataStoreFieldResponse(name="UnlockedItems", luau_type="{ string }", default_value="{}", purpose="Owned catalog item IDs."),
        DataStoreFieldResponse(name="SchemaVersion", luau_type="number", default_value="1", purpose="Supports safe future migrations."),
    ]
    return DataStoreSpecResponse(
        enabled=req.include_datastore,
        store_name=store_name,
        schema_version=1,
        retry_attempts=4,
        autosave_seconds=90,
        save_triggers=["PlayerRemoving", "game:BindToClose", "Autosave loop (90s, dirty profiles only)"],
        fields=fields,
    )


def _render_gdd_markdown(gdd: GameDesignDocResponse) -> str:
    def _bullets(items: list[str]) -> str:
        return "\n".join(f"- {item}" for item in items)

    return (
        f"# Game Design Document — {gdd.title}\n\n"
        f"> **Status:** Generated Blueprint (unverified in Roblox Studio)\n"
        f"> **Genre:** `{gdd.genre}` | **Target Players:** {gdd.target_players}\n\n"
        f"## Core Concept\n{gdd.core_concept}\n\n"
        f"## Core Gameplay Loop\n{_bullets(gdd.core_loop)}\n\n"
        f"## Mechanics\n{_bullets(gdd.mechanics)}\n\n"
        f"## Progression\n{_bullets(gdd.progression)}\n\n"
        f"## Economy & Authority Rules\n{_bullets(gdd.economy)}\n\n"
        f"## UI Map\n{_bullets(gdd.ui_map)}\n\n"
        f"## Multiplayer & Technical Notes\n{_bullets(gdd.multiplayer_notes)}\n\n"
        f"## Monetization\n{_bullets(gdd.monetization_notes)}\n"
    )


def _render_studio_checklist(
    req: GameBuildRequest, tpl: GenreTemplate, remotes: list[RemoteSpecResponse]
) -> list[str]:
    steps = [
        "Open a fresh Roblox Studio baseplate (or a test copy of your existing experience) — generated code is unverified until run in Studio.",
        "Create the folder structure under ReplicatedStorage (Remotes, Shared), ServerScriptService (Services, DataStore), ServerStorage (Templates), StarterPlayer.StarterPlayerScripts (Controllers), and StarterGui (Controllers).",
        "Paste each ModuleScript, Script, and LocalScript into its exact matching Roblox service path and script type (Script vs LocalScript vs ModuleScript).",
        "Confirm ReplicatedStorage.Remotes contains: "
        + ", ".join(f"{r.name} ({r.remote_type})" for r in remotes)
        + " (Main.server.luau also bootstraps missing remotes safely on startup).",
        "Run a local Server + 2 Players test in Studio Test tab and verify Output shows zero --!strict warnings or runtime errors.",
        f"Verify {tpl.genre_action_name} grants authoritative {tpl.primary_currency} and enforces cooldown when spammed.",
        "Verify RequestPurchase rejects unknown itemId values, non-string payloads, and insufficient balances.",
    ]
    if req.include_datastore:
        steps.append(
            "Publish to a private test place with Studio Access to API Services enabled to verify DataStoreService load/save/BindToClose behavior."
        )
    if req.include_ui:
        steps.append("Confirm HUDController ScreenGui has ResetOnSpawn = false and updates after respawn.")
    if req.include_npcs:
        steps.append("Verify NPC rig has a PrimaryPart + Humanoid and test PathfindingService on an obstacle.")
    steps.append("Check Developer Console (F9) and MicroProfiler (Ctrl+F6) for memory or heartbeat spikes before publishing.")
    return steps


def build_game_bundle(
    req: GameBuildRequest,
) -> tuple[
    GameDesignDocResponse,
    list[str],
    list[RemoteSpecResponse],
    DataStoreSpecResponse,
    list[GeneratedFileResponse],
    list[DependencyEdgeResponse],
    list[str],
]:
    """Generate a complete, modular, deterministic Roblox game architecture bundle."""
    tpl = GENRE_TEMPLATES[req.genre]
    gdd = _build_gdd(req, tpl)
    remotes = _build_remotes(tpl)
    ds = _build_datastore_spec(req, tpl)
    studio_steps = _render_studio_checklist(req, tpl, remotes)

    c1 = tpl.primary_currency
    c2 = tpl.secondary_currency
    types_path = "ReplicatedStorage/Shared/Types.luau"
    config_path = "ReplicatedStorage/Shared/GameConfig.luau"
    remotes_path = "ReplicatedStorage/Remotes/RemoteRegistry.luau"
    security_path = "ServerScriptService/Services/SecurityService.luau"
    datastore_path = "ServerScriptService/DataStore/DataService.luau"
    economy_path = "ServerScriptService/Services/EconomyService.luau"
    progression_path = "ServerScriptService/Services/ProgressionService.luau"
    gameplay_path = "ServerScriptService/Services/GameplayService.luau"
    npc_path = "ServerScriptService/Services/NpcService.luau"
    main_server_path = "ServerScriptService/Main.server.luau"
    client_ctrl_path = "StarterPlayer/StarterPlayerScripts/Controllers/GameplayController.client.luau"
    main_client_path = "StarterPlayer/StarterPlayerScripts/Main.client.luau"
    hud_path = "StarterGui/Controllers/HUDController.client.luau"
    server_storage_path = "ServerStorage/Templates/README.md"

    files: list[GeneratedFileResponse] = []

    def _add(
        path: str,
        service: str,
        script_type: str,
        role: str,
        content: str,
        depends_on: list[str],
    ) -> None:
        files.append(
            GeneratedFileResponse(
                path=path,
                service=service,
                script_type=script_type,  # type: ignore[arg-type]
                role=role,
                content=content.strip() + "\n",
                line_count=_line_count(content.strip() + "\n"),
                depends_on=depends_on,
            )
        )

    # 1. Shared Types
    _add(
        types_path,
        "ReplicatedStorage",
        "ModuleScript",
        "Shared --!strict Luau data contracts",
        f"""--!strict
-- Generated by IANKHIM ULTRA Game Builder (unverified until tested in Roblox Studio)

export type PlayerData = {{
\t{c1}: number,
\t{c2}: number,
\tXP: number,
\tLevel: number,
\tUnlockedItems: {{ string }},
\tSchemaVersion: number,
}}

export type PlayerSnapshot = {{
\t{c1}: number,
\t{c2}: number,
\tXP: number,
\tLevel: number,
\tUnlockedItems: {{ string }},
\tNote: string?,
}}

export type ShopItem = {{
\tId: string,
\tDisplayName: string,
\tCost: number,
\tCurrency: string,
}}

return table.freeze({{}})""",
        [],
    )

    # 2. Shared Frozen GameConfig
    tiers_luau = ",\n".join(
        f"\t\t{{ Level = {i}, RequiredXP = {(i - 1) * 150}, Reward{c1} = {i * 25} }}"
        for i in range(1, req.progression_tiers + 1)
    )
    _add(
        config_path,
        "ReplicatedStorage",
        "ModuleScript",
        "Frozen authoritative gameplay & economy config",
        f"""--!strict
-- Generated by IANKHIM ULTRA Game Builder (unverified until tested in Roblox Studio)

local GameConfig = {{
\tTitle = {json.dumps(req.title.strip())},
\tGenre = {json.dumps(req.genre)},
\tActionCooldownSeconds = 0.5,
\tPurchaseCooldownSeconds = 0.4,
\tBaseActionReward = 15,
\tBaseActionXP = 10,
\tDataStoreName = {json.dumps(ds.store_name)},
\tSchemaVersion = {ds.schema_version},
\tShopItems = table.freeze({{
\t\tstarter_boost = table.freeze({{
\t\t\tId = "starter_boost",
\t\t\tDisplayName = "Starter Boost",
\t\t\tCost = 100,
\t\t\tCurrency = {json.dumps(c1)},
\t\t}}),
\t\tvisual_trail = table.freeze({{
\t\t\tId = "visual_trail",
\t\t\tDisplayName = "Neon Trail",
\t\t\tCost = 250,
\t\t\tCurrency = {json.dumps(c1)},
\t\t}}),
\t}}),
\tProgressionTiers = table.freeze({{
{tiers_luau}
\t}}),
}}

return table.freeze(GameConfig)""",
        [types_path],
    )

    # 3. RemoteRegistry
    remote_entries = "\n".join(
        f'\t{{ Name = "{r.name}", ClassName = "{r.remote_type}" }},' for r in remotes
    )
    _add(
        remotes_path,
        "ReplicatedStorage",
        "ModuleScript",
        "Centralized RemoteEvent / RemoteFunction registry",
        f"""--!strict
-- Generated by IANKHIM ULTRA Game Builder (unverified until tested in Roblox Studio)
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")

local REMOTE_DEFS = table.freeze({{
{remote_entries}
}})

local RemoteRegistry = {{}}

function RemoteRegistry.EnsureFolder(): Folder
\tlocal existing = ReplicatedStorage:FindFirstChild("Remotes")
\tif existing and existing:IsA("Folder") then
\t\treturn existing
\tend
\tif RunService:IsServer() then
\t\tlocal folder = Instance.new("Folder")
\t\tfolder.Name = "Remotes"
\t\tfolder.Parent = ReplicatedStorage
\t\treturn folder
\tend
\treturn ReplicatedStorage:WaitForChild("Remotes", 10) :: Folder
end

function RemoteRegistry.BootstrapServer(): ()
\tlocal folder = RemoteRegistry.EnsureFolder()
\tfor _, def in REMOTE_DEFS do
\t\tif not folder:FindFirstChild(def.Name) then
\t\t\tlocal remote = Instance.new(def.ClassName)
\t\t\tremote.Name = def.Name
\t\t\tremote.Parent = folder
\t\tend
\tend
end

function RemoteRegistry.GetEvent(name: string): RemoteEvent
\tlocal folder = RemoteRegistry.EnsureFolder()
\treturn folder:WaitForChild(name, 10) :: RemoteEvent
end

function RemoteRegistry.GetFunction(name: string): RemoteFunction
\tlocal folder = RemoteRegistry.EnsureFolder()
\treturn folder:WaitForChild(name, 10) :: RemoteFunction
end

return RemoteRegistry""",
        [],
    )

    # 4. SecurityService
    _add(
        security_path,
        "ServerScriptService",
        "ModuleScript",
        "Server-authoritative rate limiting and payload validation",
        """--!strict
-- Generated by IANKHIM ULTRA Game Builder (unverified until tested in Roblox Studio)
local Players = game:GetService("Players")

local SecurityService = {}
local cooldowns: { [Player]: { [string]: number } } = {}

function SecurityService.Init(): ()
\tPlayers.PlayerRemoving:Connect(function(player: Player)
\t\tcooldowns[player] = nil
\tend)
end

function SecurityService.IsSafeString(value: unknown, maxLen: number): boolean
\treturn typeof(value) == "string" and #value > 0 and #value <= maxLen
end

function SecurityService.IsFinitePositive(value: unknown): boolean
\treturn typeof(value) == "number" and value == value and math.abs(value) < math.huge and value > 0
end

function SecurityService.CheckCooldown(player: Player, bucket: string, seconds: number): boolean
\tlocal now = os.clock()
\tlocal perPlayer = cooldowns[player]
\tif not perPlayer then
\t\tperPlayer = {}
\t\tcooldowns[player] = perPlayer
\tend
\tlocal last = perPlayer[bucket] or 0
\tif now - last < seconds then
\t\treturn false
\tend
\tperPlayer[bucket] = now
\treturn true
end

return SecurityService""",
        [],
    )

    # 5. DataService (if enabled)
    if req.include_datastore:
        _add(
            datastore_path,
            "ServerScriptService",
            "ModuleScript",
            "DataStoreService persistence with UpdateAsync retries & BindToClose",
            f"""--!strict
-- Generated by IANKHIM ULTRA Game Builder (unverified until tested in Roblox Studio)
local DataStoreService = game:GetService("DataStoreService")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local GameConfig = require(ReplicatedStorage.Shared.GameConfig)
local Types = require(ReplicatedStorage.Shared.Types)

local DataService = {{}}
local profiles: {{ [Player]: Types.PlayerData }} = {{}}
local loadedFlags: {{ [Player]: boolean }} = {{}}
local dirtyFlags: {{ [Player]: boolean }} = {{}}
local store: DataStore? = nil

local function defaultProfile(): Types.PlayerData
\treturn {{
\t\t{c1} = 0,
\t\t{c2} = 0,
\t\tXP = 0,
\t\tLevel = 1,
\t\tUnlockedItems = {{}},
\t\tSchemaVersion = GameConfig.SchemaVersion,
\t}}
end

local function reconcile(raw: any): Types.PlayerData
\tlocal base = defaultProfile()
\tif typeof(raw) ~= "table" then
\t\treturn base
\tend
\tif typeof(raw.{c1}) == "number" then base.{c1} = raw.{c1} end
\tif typeof(raw.{c2}) == "number" then base.{c2} = raw.{c2} end
\tif typeof(raw.XP) == "number" then base.XP = raw.XP end
\tif typeof(raw.Level) == "number" then base.Level = math.max(1, math.floor(raw.Level)) end
\tif typeof(raw.UnlockedItems) == "table" then base.UnlockedItems = table.clone(raw.UnlockedItems) end
\treturn base
end

function DataService.Init(): ()
\tlocal ok, result = pcall(function()
\t\treturn DataStoreService:GetDataStore(GameConfig.DataStoreName)
\tend)
\tif ok then
\t\tstore = result
\telse
\t\twarn("[DataService] DataStore unavailable (offline Studio test?):", result)
\tend
end

function DataService.LoadPlayer(player: Player): Types.PlayerData
\tif not store then
\t\tlocal fallback = defaultProfile()
\t\tprofiles[player] = fallback
\t\tloadedFlags[player] = false
\t\treturn fallback
\tend
\tlocal key = `player_{{player.UserId}}`
\tfor attempt = 1, 4 do
\t\tlocal ok, data = pcall(function()
\t\t\treturn (store :: DataStore):GetAsync(key)
\t\tend)
\t\tif ok then
\t\t\tlocal profile = reconcile(data)
\t\t\tprofiles[player] = profile
\t\t\tloadedFlags[player] = true
\t\t\treturn profile
\t\tend
\t\tif attempt < 4 then
\t\t\ttask.wait(2 ^ (attempt - 1))
\t\tend
\tend
\tlocal safeFallback = defaultProfile()
\tprofiles[player] = safeFallback
\tloadedFlags[player] = false
\treturn safeFallback
end

function DataService.Get(player: Player): Types.PlayerData?
\treturn profiles[player]
end

function DataService.MarkDirty(player: Player): ()
\tdirtyFlags[player] = true
end

function DataService.SavePlayer(player: Player): boolean
\tif not store or not loadedFlags[player] then
\t\treturn false
\tend
\tlocal snapshot = profiles[player]
\tif not snapshot then
\t\treturn false
\tend
\tlocal key = `player_{{player.UserId}}`
\tfor attempt = 1, 4 do
\t\tlocal ok, err = pcall(function()
\t\t\t(store :: DataStore):UpdateAsync(key, function(_old: any)
\t\t\t\treturn table.clone(snapshot)
\t\t\tend)
\t\tend)
\t\tif ok then
\t\t\tdirtyFlags[player] = false
\t\t\treturn true
\t\tend
\t\tif attempt < 4 then
\t\t\ttask.wait(2 ^ (attempt - 1))
\t\telse
\t\t\twarn("[DataService] Failed to save player", player.UserId, err)
\t\tend
\tend
\treturn false
end

function DataService.Start(): ()
\tPlayers.PlayerRemoving:Connect(function(player: Player)
\t\tDataService.SavePlayer(player)
\t\tprofiles[player] = nil
\t\tloadedFlags[player] = nil
\t\tdirtyFlags[player] = nil
\tend)
\tgame:BindToClose(function()
\t\tfor _, player in Players:GetPlayers() do
\t\t\ttask.spawn(DataService.SavePlayer, player)
\t\tend
\t\ttask.wait(3)
\tend)
\ttask.spawn(function()
\t\twhile true do
\t\t\ttask.wait({ds.autosave_seconds})
\t\t\tfor player, isDirty in dirtyFlags do
\t\t\t\tif isDirty and player.Parent == Players then
\t\t\t\t\ttask.spawn(DataService.SavePlayer, player)
\t\t\t\tend
\t\t\tend
\t\tend
\tend)
end

return DataService""",
            [config_path, types_path],
        )

    # 6. EconomyService
    eco_deps = [config_path, remotes_path, security_path, types_path]
    if req.include_datastore:
        eco_deps.append(datastore_path)
    state_get = (
        "DataService.Get(player)"
        if req.include_datastore
        else "runtimeProfiles[player]"
    )
    state_dirty = "DataService.MarkDirty(player)" if req.include_datastore else "-- in-memory mode"
    ds_require = (
        "local DataService = require(script.Parent.Parent.DataStore.DataService)\n"
        if req.include_datastore
        else (
            "local Players = game:GetService(\"Players\")\n"
            f"local runtimeProfiles: {{ [Player]: Types.PlayerData }} = {{}}\n"
        )
    )
    init_player_fn = (
        ""
        if req.include_datastore
        else (
            f"\nfunction EconomyService.InitPlayer(player: Player): ()\n"
            f"\truntimeProfiles[player] = {{\n"
            f"\t\t{c1} = 0,\n"
            f"\t\t{c2} = 0,\n"
            f"\t\tXP = 0,\n"
            f"\t\tLevel = 1,\n"
            f"\t\tUnlockedItems = {{}},\n"
            f"\t\tSchemaVersion = GameConfig.SchemaVersion,\n"
            f"\t}}\n"
            f"end\n"
        )
    )
    eco_cleanup = (
        ""
        if req.include_datastore
        else (
            "\tPlayers.PlayerRemoving:Connect(function(player: Player)\n"
            "\t\truntimeProfiles[player] = nil\n"
            "\t\tpurchaseLocks[player] = nil\n"
            "\tend)\n"
        )
    )
    _add(
        economy_path,
        "ServerScriptService",
        "ModuleScript",
        "Server-authoritative currency & catalog purchase service",
        f"""--!strict
-- Generated by IANKHIM ULTRA Game Builder (unverified until tested in Roblox Studio)
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local GameConfig = require(ReplicatedStorage.Shared.GameConfig)
local Types = require(ReplicatedStorage.Shared.Types)
local RemoteRegistry = require(ReplicatedStorage.Remotes.RemoteRegistry)
local SecurityService = require(script.Parent.SecurityService)
{ds_require}
local EconomyService = {{}}
local purchaseLocks: {{ [Player]: boolean }} = {{}}

function EconomyService.GetProfile(player: Player): Types.PlayerData?
\treturn {state_get}
end
{init_player_fn}
function EconomyService.BroadcastSnapshot(player: Player, note: string?): ()
\tlocal profile = EconomyService.GetProfile(player)
\tif not profile then
\t\treturn
\tend
\tlocal ev = RemoteRegistry.GetEvent("StateUpdated")
\tev:FireClient(player, {{
\t\tcoins = profile.{c1},
\t\tgems = profile.{c2},
\t\tlevel = profile.Level,
\t\txp = profile.XP,
\t\tnote = note,
\t}})
end

function EconomyService.GrantPrimary(player: Player, amount: number): boolean
\tif not SecurityService.IsFinitePositive(amount) then
\t\treturn false
\tend
\tlocal profile = EconomyService.GetProfile(player)
\tif not profile then
\t\treturn false
\tend
\tprofile.{c1} += math.floor(amount)
\t{state_dirty}
\tEconomyService.BroadcastSnapshot(player, nil)
\treturn true
end

function EconomyService.HandlePurchase(player: Player, rawItemId: unknown): ()
\tif not SecurityService.IsSafeString(rawItemId, 64) then
\t\treturn
\tend
\tif not SecurityService.CheckCooldown(player, "purchase", GameConfig.PurchaseCooldownSeconds) then
\t\treturn
\tend
\tif purchaseLocks[player] then
\t\treturn
\tend
\tpurchaseLocks[player] = true

\tlocal itemId = rawItemId :: string
\tlocal item = (GameConfig.ShopItems :: any)[itemId]
\tlocal profile = EconomyService.GetProfile(player)
\tif item and profile and profile.{c1} >= item.Cost then
\t\tif not table.find(profile.UnlockedItems, itemId) then
\t\t\tprofile.{c1} -= item.Cost
\t\t\ttable.insert(profile.UnlockedItems, itemId)
\t\t\t{state_dirty}
\t\t\tEconomyService.BroadcastSnapshot(player, `Unlocked {{item.DisplayName}}`)
\t\tend
\tend
\tpurchaseLocks[player] = nil
end

function EconomyService.Start(): ()
{eco_cleanup}\tRemoteRegistry.GetEvent("RequestPurchase").OnServerEvent:Connect(EconomyService.HandlePurchase)
end

return EconomyService""",
        eco_deps,
    )

    # 7. ProgressionService
    prog_deps = [config_path, economy_path]
    _add(
        progression_path,
        "ServerScriptService",
        "ModuleScript",
        "XP, level progression, and leaderstats sync",
        f"""--!strict
-- Generated by IANKHIM ULTRA Game Builder (unverified until tested in Roblox Studio)
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local GameConfig = require(ReplicatedStorage.Shared.GameConfig)
local EconomyService = require(script.Parent.EconomyService)

local ProgressionService = {{}}

function ProgressionService.SetupLeaderstats(player: Player): ()
\tlocal profile = EconomyService.GetProfile(player)
\tif not profile then
\t\treturn
\tend
\tlocal folder = Instance.new("Folder")
\tfolder.Name = "leaderstats"
\tfolder.Parent = player

\tlocal currency = Instance.new("IntValue")
\tcurrency.Name = {json.dumps(c1)}
\tcurrency.Value = profile.{c1}
\tcurrency.Parent = folder

\tlocal level = Instance.new("IntValue")
\tlevel.Name = "Level"
\tlevel.Value = profile.Level
\tlevel.Parent = folder
end

function ProgressionService.SyncLeaderstats(player: Player): ()
\tlocal profile = EconomyService.GetProfile(player)
\tlocal folder = player:FindFirstChild("leaderstats")
\tif not profile or not folder then
\t\treturn
\tend
\tlocal currency = folder:FindFirstChild({json.dumps(c1)}) :: IntValue?
\tif currency then currency.Value = profile.{c1} end
\tlocal level = folder:FindFirstChild("Level") :: IntValue?
\tif level then level.Value = profile.Level end
end

function ProgressionService.AwardXP(player: Player, amount: number): ()
\tlocal profile = EconomyService.GetProfile(player)
\tif not profile or amount <= 0 then
\t\treturn
\tend
\tprofile.XP += math.floor(amount)
\tfor _, tier in GameConfig.ProgressionTiers do
\t\tif profile.XP >= tier.RequiredXP and profile.Level < tier.Level then
\t\t\tprofile.Level = tier.Level
\t\t\tEconomyService.GrantPrimary(player, tier.Reward{c1})
\t\tend
\tend
\tProgressionService.SyncLeaderstats(player)
\tEconomyService.BroadcastSnapshot(player, nil)
end

return ProgressionService""",
        prog_deps,
    )

    # 8. GameplayService
    _add(
        gameplay_path,
        "ServerScriptService",
        "ModuleScript",
        f"Genre-specific core gameplay loop ({req.genre})",
        f"""--!strict
-- Generated by IANKHIM ULTRA Game Builder (unverified until tested in Roblox Studio)
-- {tpl.gameplay_comment}
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local GameConfig = require(ReplicatedStorage.Shared.GameConfig)
local RemoteRegistry = require(ReplicatedStorage.Remotes.RemoteRegistry)
local SecurityService = require(script.Parent.SecurityService)
local EconomyService = require(script.Parent.EconomyService)
local ProgressionService = require(script.Parent.ProgressionService)

local GameplayService = {{}}

local function onCoreAction(player: Player, actionKey: unknown): ()
\tif not SecurityService.IsSafeString(actionKey, 64) then
\t\treturn
\tend
\tif not SecurityService.CheckCooldown(player, "core_action", GameConfig.ActionCooldownSeconds) then
\t\treturn
\tend
\t-- Authoritative server reward for {tpl.gameplay_reward_action}
\tEconomyService.GrantPrimary(player, GameConfig.BaseActionReward)
\tProgressionService.AwardXP(player, GameConfig.BaseActionXP)
end

function GameplayService.Start(): ()
\tRemoteRegistry.GetEvent({json.dumps(tpl.genre_action_name)}).OnServerEvent:Connect(onCoreAction)
\tRemoteRegistry.GetFunction("GetSnapshot").OnServerInvoke = function(player: Player)
\t\tif not SecurityService.CheckCooldown(player, "snapshot", 1.0) then
\t\t\treturn nil
\t\tend
\t\tlocal profile = EconomyService.GetProfile(player)
\t\tif not profile then
\t\t\treturn nil
\t\tend
\t\treturn {{
\t\t\t{c1} = profile.{c1},
\t\t\t{c2} = profile.{c2},
\t\t\tXP = profile.XP,
\t\t\tLevel = profile.Level,
\t\t\tUnlockedItems = table.clone(profile.UnlockedItems),
\t\t\tNote = nil,
\t\t}}
\tend
end

return GameplayService""",
        [config_path, remotes_path, security_path, economy_path, progression_path],
    )

    # 9. Optional NpcService
    if req.include_npcs:
        _add(
            npc_path,
            "ServerScriptService",
            "ModuleScript",
            "Server-side PathfindingService NPC navigation helper",
            """--!strict
-- Generated by IANKHIM ULTRA Game Builder (unverified until tested in Roblox Studio)
local PathfindingService = game:GetService("PathfindingService")

local NpcService = {}

function NpcService.MoveAlongPath(npcModel: Model, targetPos: Vector3): boolean
\tlocal humanoid = npcModel:FindFirstChildOfClass("Humanoid")
\tlocal root = npcModel.PrimaryPart
\tif not humanoid or not root then
\t\treturn false
\tend
\tlocal path = PathfindingService:CreatePath({
\t\tAgentRadius = 2.0,
\t\tAgentHeight = 5.0,
\t\tAgentCanJump = true,
\t})
\tlocal ok = pcall(function()
\t\tpath:ComputeAsync(root.Position, targetPos)
\tend)
\tif not ok or path.Status ~= Enum.PathStatus.Success then
\t\treturn false
\tend
\tfor _, waypoint in path:GetWaypoints() do
\t\tif waypoint.Action == Enum.PathWaypointAction.Jump then
\t\t\thumanoid.Jump = true
\t\tend
\t\thumanoid:MoveTo(waypoint.Position)
\t\thumanoid.MoveToFinished:Wait()
\tend
\treturn true
end

return NpcService""",
            [],
        )

    # 10. Main.server.luau Bootstrap
    server_deps = [remotes_path, security_path, economy_path, progression_path, gameplay_path]
    if req.include_datastore:
        server_deps.append(datastore_path)
    if req.include_npcs:
        server_deps.append(npc_path)
    ds_boot_req = (
        "local DataService = require(script.DataStore.DataService)\n"
        if req.include_datastore
        else ""
    )
    ds_boot_init = "DataService.Init()\nDataService.Start()\n" if req.include_datastore else ""
    ds_load_call = (
        "DataService.LoadPlayer(player)\n"
        if req.include_datastore
        else "EconomyService.InitPlayer(player)\n"
    )
    _add(
        main_server_path,
        "ServerScriptService",
        "Script",
        "Deterministic server bootstrap (Init -> Start)",
        f"""--!strict
-- Generated by IANKHIM ULTRA Game Builder (unverified until tested in Roblox Studio)
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local RemoteRegistry = require(ReplicatedStorage.Remotes.RemoteRegistry)
local SecurityService = require(script.Services.SecurityService)
{ds_boot_req}local EconomyService = require(script.Services.EconomyService)
local ProgressionService = require(script.Services.ProgressionService)
local GameplayService = require(script.Services.GameplayService)

RemoteRegistry.BootstrapServer()
SecurityService.Init()
{ds_boot_init}EconomyService.Start()
GameplayService.Start()

local function onPlayerAdded(player: Player): ()
\t{ds_load_call}\tProgressionService.SetupLeaderstats(player)
\tEconomyService.BroadcastSnapshot(player, "Welcome!")
end

for _, player in Players:GetPlayers() do
\ttask.spawn(onPlayerAdded, player)
end
Players.PlayerAdded:Connect(onPlayerAdded)""",
        server_deps,
    )

    # 11. Client GameplayController
    _add(
        client_ctrl_path,
        "StarterPlayer/StarterPlayerScripts",
        "LocalScript",
        "Client intent forwarding and server snapshot listener",
        f"""--!strict
-- Generated by IANKHIM ULTRA Game Builder (unverified until tested in Roblox Studio)
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local UserInputService = game:GetService("UserInputService")

local RemoteRegistry = require(ReplicatedStorage:WaitForChild("Remotes"):WaitForChild("RemoteRegistry"))
local ActionRemote = RemoteRegistry.GetEvent({json.dumps(tpl.genre_action_name)})
local StateUpdated = RemoteRegistry.GetEvent("StateUpdated")

StateUpdated.OnClientEvent:Connect(function(snapshot: any)
\tif typeof(snapshot) == "table" then
\t\tprint("[Client] State updated:", snapshot.coins, snapshot.level, snapshot.note)
\tend
end)

UserInputService.InputBegan:Connect(function(input: InputObject, gameProcessed: boolean)
\tif gameProcessed then
\t\treturn
\tend
\tif input.KeyCode == Enum.KeyCode.E then
\t\tActionRemote:FireServer({json.dumps(tpl.gameplay_reward_action)})
\tend
end)""",
        [remotes_path],
    )

    # 12. Client Main Bootstrap
    _add(
        main_client_path,
        "StarterPlayer/StarterPlayerScripts",
        "LocalScript",
        "Client entry script",
        f"""--!strict
-- Generated by IANKHIM ULTRA Game Builder (unverified until tested in Roblox Studio)
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local GameConfig = require(ReplicatedStorage:WaitForChild("Shared"):WaitForChild("GameConfig"))

print(`[Client] Loaded {{GameConfig.Title}} ({{GameConfig.Genre}})`)""",
        [config_path],
    )

    # 13. Optional HUDController
    if req.include_ui:
        _add(
            hud_path,
            "StarterGui",
            "LocalScript",
            "Responsive HUD wiring (ResetOnSpawn = false)",
            f"""--!strict
-- Generated by IANKHIM ULTRA Game Builder (unverified until tested in Roblox Studio)
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local player = Players.LocalPlayer
local playerGui = player:WaitForChild("PlayerGui")
local RemoteRegistry = require(ReplicatedStorage:WaitForChild("Remotes"):WaitForChild("RemoteRegistry"))

local screenGui = Instance.new("ScreenGui")
screenGui.Name = "GameHUD"
screenGui.ResetOnSpawn = false
screenGui.Parent = playerGui

local statusLabel = Instance.new("TextLabel")
statusLabel.Name = "StatusLabel"
statusLabel.Size = UDim2.fromScale(0.28, 0.06)
statusLabel.Position = UDim2.fromScale(0.02, 0.02)
statusLabel.BackgroundTransparency = 0.25
statusLabel.TextScaled = true
statusLabel.Text = {json.dumps(f"{req.title.strip()} · Loading...")}
statusLabel.Parent = screenGui

RemoteRegistry.GetEvent("StateUpdated").OnClientEvent:Connect(function(snapshot: any)
\tif typeof(snapshot) == "table" then
\t\tstatusLabel.Text = `{c1}: {{snapshot.coins or 0}} | Lv {{snapshot.level or 1}}`
\tend
end)""",
            [remotes_path],
        )

    # 14. ServerStorage README
    _add(
        server_storage_path,
        "ServerStorage",
        "Markdown",
        "Guidance for private server-only prefabs and secrets",
        f"# ServerStorage Templates — {req.title.strip()}\n\nPlace secret drop weights, admin lists, enemy rigs, and map prefabs here (never in `ReplicatedStorage`).\n",
        [],
    )

    # 15. Docs: GDD, Dependency Map, Remotes Manifest, Studio Checklist
    _add(
        "docs/GAME_DESIGN.md",
        "docs",
        "Markdown",
        "Structured Game Design Document",
        _render_gdd_markdown(gdd),
        [],
    )

    edges: list[DependencyEdgeResponse] = []
    for f in files:
        for dep in f.depends_on:
            edges.append(
                DependencyEdgeResponse(
                    from_path=f.path,
                    to_path=dep,
                    reason=f"{f.path.split('/')[-1]} imports/requires {dep.split('/')[-1]}",
                )
            )

    dep_md_lines = [
        f"# Dependency Map — {req.title.strip()}",
        "",
        "| Module | Depends On |",
        "|---|---|",
    ]
    for f in files:
        deps_text = ", ".join(f"`{d}`" for d in f.depends_on) if f.depends_on else "*(none)*"
        dep_md_lines.append(f"| `{f.path}` | {deps_text} |")
    _add(
        "docs/DEPENDENCY_MAP.md",
        "docs",
        "Markdown",
        "Module dependency table across Roblox services",
        "\n".join(dep_md_lines),
        [],
    )

    _add(
        "docs/REMOTES_MANIFEST.json",
        "docs",
        "JSON",
        "Machine-readable RemoteEvent/RemoteFunction contract manifest",
        json.dumps([r.model_dump() for r in remotes], indent=2),
        [],
    )

    checklist_md = (
        f"# Roblox Studio Integration & Test Checklist — {req.title.strip()}\n\n"
        "> **Important:** All generated scripts are **unverified** until executed inside Roblox Studio.\n\n"
        + "\n".join(f"- [ ] {step}" for step in studio_steps)
        + "\n"
    )
    _add(
        "docs/STUDIO_TEST_CHECKLIST.md",
        "docs",
        "Markdown",
        "Manual Roblox Studio integration and testing guide",
        checklist_md,
        [],
    )

    folder_tree = sorted(
        {
            "/".join(f.path.split("/")[:-1])
            for f in files
            if "/" in f.path
        }
    )

    return gdd, folder_tree, remotes, ds, files, edges, studio_steps
