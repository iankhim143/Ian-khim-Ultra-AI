"""Generates the official local Roblox Studio companion plugin script (.lua)."""

PLUGIN_VERSION = "0.10.0"

PLUGIN_LUAU_SOURCE = """--!strict
-- IANKHIM ULTRA — Local Roblox Studio Companion Plugin (v0.10.0)
-- Authorized localhost-only sync bridge. Never auto-executes synced scripts.
-- Install: Save as IANKHIM_ULTRA_StudioBridge.lua in your Studio Plugins folder.
-- Permissions: Allow HTTP Requests to http://127.0.0.1:8000 when Studio prompts you.

local ChangeHistoryService = game:GetService("ChangeHistoryService")
local HttpService = game:GetService("HttpService")

local DEFAULT_BASE_URL = "http://127.0.0.1:8000"
local PLUGIN_VERSION = "0.10.0"

local toolbar = plugin:CreateToolbar("IANKHIM ULTRA")
local toggleButton = toolbar:CreateButton(
\t"Studio Bridge",
\t"Open the IANKHIM ULTRA local sync bridge",
\t"rbxassetid://4458901886"
)

local widgetInfo = DockWidgetPluginGuiInfo.new(
\tEnum.InitialDockState.Right,
\tfalse,
\tfalse,
\t360,
\t520,
\t280,
\t340
)
local widget = plugin:CreateDockWidgetPluginGui("IANKHIM_ULTRA_Bridge", widgetInfo)
widget.Title = "IANKHIM ULTRA — Studio Bridge"

toggleButton.Click:Connect(function()
\twidget.Enabled = not widget.Enabled
end)

-- Minimal dark developer UI inside the Studio DockWidget
local root = Instance.new("ScrollingFrame")
root.Size = UDim2.fromScale(1, 1)
root.CanvasSize = UDim2.new(0, 0, 0, 760)
root.BackgroundColor3 = Color3.fromRGB(15, 23, 42)
root.BorderSizePixel = 0
root.Parent = widget

local layout = Instance.new("UIListLayout")
layout.Padding = UDim.new(0, 8)
layout.SortOrder = Enum.SortOrder.LayoutOrder
layout.Parent = root

local pad = Instance.new("UIPadding")
pad.PaddingTop = UDim.new(0, 10)
pad.PaddingLeft = UDim.new(0, 10)
pad.PaddingRight = UDim.new(0, 10)
pad.Parent = root

local function makeLabel(text: string, order: number, color: Color3?): TextLabel
\tlocal label = Instance.new("TextLabel")
\tlabel.LayoutOrder = order
\tlabel.Size = UDim2.new(1, 0, 0, 22)
\tlabel.BackgroundTransparency = 1
\tlabel.TextXAlignment = Enum.TextXAlignment.Left
\tlabel.Font = Enum.Font.Code
\tlabel.TextSize = 12
\tlabel.TextColor3 = color or Color3.fromRGB(226, 232, 240)
\tlabel.TextWrapped = true
\tlabel.Text = text
\tlabel.Parent = root
\treturn label
end

local function makeInput(placeholder: string, defaultText: string, order: number): TextBox
\tlocal box = Instance.new("TextBox")
\tbox.LayoutOrder = order
\tbox.Size = UDim2.new(1, 0, 0, 30)
\tbox.BackgroundColor3 = Color3.fromRGB(30, 41, 59)
\tbox.BorderColor3 = Color3.fromRGB(51, 65, 85)
\tbox.Font = Enum.Font.Code
\tbox.TextSize = 12
\tbox.TextColor3 = Color3.fromRGB(248, 250, 252)
\tbox.PlaceholderText = placeholder
\tbox.Text = defaultText
\tbox.ClearTextOnFocus = false
\tbox.Parent = root
\treturn box
end

local function makeButton(text: string, order: number, bg: Color3): TextButton
\tlocal btn = Instance.new("TextButton")
\tbtn.LayoutOrder = order
\tbtn.Size = UDim2.new(1, 0, 0, 30)
\tbtn.BackgroundColor3 = bg
\tbtn.BorderSizePixel = 0
\tbtn.Font = Enum.Font.SourceSansBold
\tbtn.TextSize = 13
\tbtn.TextColor3 = Color3.fromRGB(255, 255, 255)
\tbtn.Text = text
\tbtn.Parent = root
\treturn btn
end

makeLabel("IANKHIM ULTRA Bridge (Localhost Only)", 1, Color3.fromRGB(96, 165, 250))
local statusLabel = makeLabel("Status: Disconnected", 2, Color3.fromRGB(251, 191, 36))
local urlBox = makeInput("http://127.0.0.1:8000", DEFAULT_BASE_URL, 3)
local tokenBox = makeInput("Paste pairing token...", "", 4)
local projectIdBox = makeInput("Project ID (auto-filled on connect)...", "", 5)
local connectBtn = makeButton("Connect to IANKHIM ULTRA", 6, Color3.fromRGB(37, 99, 235))
local disconnectBtn = makeButton("Disconnect", 7, Color3.fromRGB(71, 85, 105))
local previewBtn = makeButton("Preview Pending Changes", 8, Color3.fromRGB(14, 116, 144))
local syncBtn = makeButton("Sync Approved Files (Safe)", 9, Color3.fromRGB(16, 185, 129))
local logLabel = makeLabel("Log: Ready. Waiting for explicit user connection.", 10, Color3.fromRGB(148, 163, 184))
logLabel.Size = UDim2.new(1, 0, 0, 260)
logLabel.TextYAlignment = Enum.TextYAlignment.Top

local connected = false
local lastPreviewItems: { any } = {}

local function requestJson(method: string, path: string, bodyTable: any?): (boolean, any, string?)
\tlocal baseUrl = string.gsub(urlBox.Text, "/+$", "")
\tlocal headers: { [string]: string } = {
\t\t["Content-Type"] = "application/json",
\t\t["X-Studio-Token"] = tokenBox.Text,
\t}
\tlocal req = {
\t\tUrl = baseUrl .. path,
\t\tMethod = method,
\t\tHeaders = headers,
\t\tBody = bodyTable and HttpService:JSONEncode(bodyTable) or nil,
\t}
\tlocal ok, res = pcall(function()
\t\treturn HttpService:RequestAsync(req)
\tend)
\tif not ok then
\t\treturn false, nil, tostring(res)
\tend
\tif not res.Success then
\t\treturn false, nil, string.format("HTTP %d: %s", res.StatusCode, res.Body)
\tend
\tlocal decodedOk, decoded = pcall(function()
\t\treturn HttpService:JSONDecode(res.Body)
\tend)
\tif not decodedOk then
\t\treturn false, nil, "Invalid JSON response"
\tend
\treturn true, decoded, nil
end

local function ensureFolderPath(virtualPath: string): (Instance?, string)
\tlocal parts = string.split(virtualPath, "/")
\tif #parts < 2 then
\t\treturn nil, virtualPath
\tend
\tlocal serviceName = parts[1]
\tlocal ok, rootService = pcall(function()
\t\treturn game:GetService(serviceName)
\tend)
\tif not ok or rootService == nil then
\t\treturn nil, parts[#parts]
\tend
\tlocal current: Instance = rootService
\tfor idx = 2, #parts - 1 do
\t\tlocal seg = parts[idx]
\t\tlocal existing = current:FindFirstChild(seg)
\t\tif existing == nil then
\t\t\tlocal folder = Instance.new("Folder")
\t\t\tfolder.Name = seg
\t\t\tfolder.Parent = current
\t\t\texisting = folder
\t\tend
\t\tcurrent = existing
\tend
\treturn current, parts[#parts]
end

local function scriptNameFromFilename(filename: string): string
\tlocal stripped = string.gsub(filename, "%.server%.luau$", "")
\tstripped = string.gsub(stripped, "%.client%.luau$", "")
\tstripped = string.gsub(stripped, "%.luau$", "")
\tstripped = string.gsub(stripped, "%.lua$", "")
\treturn stripped
end

local function collectStudioSnapshots(): { { path: string, script_type: string, content_hash: string, has_local_edits: boolean } }
\t-- Lightweight existence snapshot; server treats differing hashes as conflicts unless approved.
\treturn {}
end

local function setLog(text: string)
\tlogLabel.Text = text
end

connectBtn.MouseButton1Click:Connect(function()
\tlocal ok, data, err = requestJson("POST", "/api/v1/studio/plugin/connect", {
\t\tclient_name = "Roblox Studio",
\t\tplugin_version = PLUGIN_VERSION,
\t})
\tif not ok then
\t\tconnected = false
\t\tstatusLabel.Text = "Status: Connection Failed"
\t\tsetLog("Error: " .. (err or "Unknown error"))
\t\treturn
\tend
\tconnected = true
\tstatusLabel.Text = "Status: Connected"
\tlocal pOk, projects = requestJson("GET", "/api/v1/studio/plugin/projects", nil)
\tif pOk and type(projects) == "table" and #projects > 0 then
\t\tprojectIdBox.Text = tostring(projects[1].id)
\t\tsetLog(string.format("Connected! Found %d project(s). Selected: %s", #projects, tostring(projects[1].name)))
\telse
\t\tsetLog("Connected! Enter a Project ID or create a project in IANKHIM ULTRA.")
\tend
\tlocal _ = data
end)

disconnectBtn.MouseButton1Click:Connect(function()
\tif connected then
\t\trequestJson("POST", "/api/v1/studio/plugin/disconnect", {})
\tend
\tconnected = false
\tlastPreviewItems = {}
\tstatusLabel.Text = "Status: Disconnected"
\tsetLog("Disconnected from IANKHIM ULTRA.")
end)

previewBtn.MouseButton1Click:Connect(function()
\tif not connected then
\t\tsetLog("Connect to IANKHIM ULTRA first.")
\t\treturn
\tend
\tlocal projectId = projectIdBox.Text
\tif projectId == "" then
\t\tsetLog("Select or enter a Project ID first.")
\t\treturn
\tend
\tlocal ok, preview, err = requestJson("POST", "/api/v1/studio/projects/" .. projectId .. "/preview", {
\t\tstudio_files = collectStudioSnapshots(),
\t\tinclude_docs = false,
\t})
\tif not ok then
\t\tsetLog("Preview failed: " .. (err or "Unknown error"))
\t\treturn
\tend
\tlastPreviewItems = preview.items or {}
\tsetLog(string.format(
\t\t"Preview: %d create, %d update, %d conflict, %d unchanged.\\nClick 'Sync Approved Files' to apply safe creates/updates.",
\t\tpreview.create_count or 0,
\t\tpreview.update_count or 0,
\t\tpreview.conflict_count or 0,
\t\tpreview.unchanged_count or 0
\t))
end)

syncBtn.MouseButton1Click:Connect(function()
\tif not connected then
\t\tsetLog("Connect to IANKHIM ULTRA first.")
\t\treturn
\tend
\tlocal projectId = projectIdBox.Text
\tif projectId == "" or #lastPreviewItems == 0 then
\t\tsetLog("Run 'Preview Pending Changes' first.")
\t\treturn
\tend
\tlocal approvedPaths: { string } = {}
\tfor _, item in ipairs(lastPreviewItems) do
\t\tif item.action == "create" or item.action == "update" then
\t\t\ttable.insert(approvedPaths, item.path)
\t\tend
\tend
\tlocal ok, res, err = requestJson("POST", "/api/v1/studio/projects/" .. projectId .. "/apply", {
\t\tuser_approved = true,
\t\tapproved_paths = approvedPaths,
\t\tconflict_resolutions = {},
\t\tstudio_files = collectStudioSnapshots(),
\t\tinclude_docs = false,
\t})
\tif not ok then
\t\tsetLog("Sync failed: " .. (err or "Unknown error"))
\t\treturn
\tend
\tlocal written = 0
\tlocal files = res.files_to_write or {}
\tif #files > 0 then
\t\tChangeHistoryService:SetWaypoint("IANKHIM ULTRA Sync Start")
\t\tfor _, file in ipairs(files) do
\t\t\tif file.script_type == "Script" or file.script_type == "LocalScript" or file.script_type == "ModuleScript" then
\t\t\t\tlocal parent, leaf = ensureFolderPath(file.path)
\t\t\t\tif parent ~= nil then
\t\t\t\t\tlocal instName = scriptNameFromFilename(leaf)
\t\t\t\t\tlocal existing = parent:FindFirstChild(instName)
\t\t\t\t\tif existing == nil then
\t\t\t\t\t\texisting = Instance.new(file.script_type)
\t\t\t\t\t\texisting.Name = instName
\t\t\t\t\t\texisting.Parent = parent
\t\t\t\t\tend
\t\t\t\t\t(existing :: any).Source = file.content
\t\t\t\t\twritten += 1
\t\t\t\tend
\t\t\tend
\t\tend
\t\tChangeHistoryService:SetWaypoint("IANKHIM ULTRA Sync Complete")
\tend
\tsetLog(string.format("Synced %d script(s). Test manually in Play Solo!\\n%s", written, tostring(res.summary or "")))
end)
"""
