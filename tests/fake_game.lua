-- A stand-in for the game, for the offline tests: enough of its functions for the addon to load, and frames that keep real sizes and places
-- (points, widths, scroll frames), so a test can ask where things end up and whether a text fits. Nothing here is the game's code.
local calls = { binds = {}, cvars = {}, saved = 0, popups = {}, hooks = {}, overrides = {} }
_G.__calls = calls
-- Strict like the game: every method of a stub frame must be called WITH the frame (frame:Method(), not frame.Method()). The game
-- raises an error when the frame is missing; a stub that ignores it lets a dot-call pass every test (that hid the X bag-item bug of
-- 1.3.155). isProxy is weak so frames can still be collected.
local isProxy = setmetatable({}, { __mode = "k" })
local function strict(name, fn)
    return function(s, ...)
        if not isProxy[s] then error("method '" .. tostring(name) .. "' called without its frame (a dot where a colon belongs): got " .. type(s), 2) end
        return fn(s, ...)
    end
end
local function proxy(name)
    local t = {}
    local mt = {}
    mt.__index = function(self, k)
        local v = mt.__raw(self, k)
        if type(v) == "function" then return strict(k, v) end
        return v
    end
    mt.__raw = function(self, k)
        -- Lowercase names are plain data fields in the game (picker.built, row.pad): unset means nil, not a method.
        if type(k) == "string" and k:match("^%l") then return nil end
        if k == "GetName" then return function() return name end end
        if k == "GetRect" then return function() return 100, 100, 50, 20 end end
        if k == "GetCenter" then return function() return 125, 110 end end
        if k == "GetEffectiveScale" then return function() return 1 end end
        -- child frames a template provides (win.Inset, win.CloseButton) are tables, not methods
        if k == "Inset" or k == "CloseButton" then local c = proxy(k); rawset(self, k, c); return c end
        if k == "GetStringWidth" then return function() return 40 end end
        if k == "GetTextWidth" then return function() return 60 end end
        if k == "Click" then return function(s) local sc = rawget(s, "__scripts"); if sc and sc.OnClick then sc.OnClick(s, "LeftButton", false) end end end
        if k == "GetText" then return function(s) return rawget(s, "__text") end end
        if k == "SetText" then return function(s, v) rawset(s, "__text", v); local o = rawget(s, "__owner"); if o then rawset(o, "__fstext", v) end end end
        if k == "IsEnabled" then return function() return true end end
        -- a frame is shown until it is hidden, like in the game
        if k == "IsShown" or k == "IsVisible" then return function(s) return rawget(s, "__hidden") ~= true end end
        -- Hide and Show run the frame's OnHide / OnShow, but only when the state really changes, as in the game
        if k == "Hide" then return function(s)
            if rawget(s, "__hidden") ~= true then
                rawset(s, "__hidden", true)
                local sc = rawget(s, "__scripts"); if sc and sc.OnHide then sc.OnHide(s) end
            end
        end end
        if k == "Show" then return function(s)
            if rawget(s, "__hidden") == true then
                rawset(s, "__hidden", nil)
                local sc = rawget(s, "__scripts"); if sc and sc.OnShow then sc.OnShow(s) end
            end
        end end
        if k == "SetShown" then return function(s, on) if on then s:Show() else s:Hide() end end end
        if k == "GetFrameLevel" then return function() return 1 end end
        if k == "GetVerticalScroll" or k == "GetVerticalScrollRange" or k == "GetTop" or k == "GetBottom" then return function() return 0 end end
        if k == "SetScript" then return function(s, ev, fn) rawset(s, "__scripts", rawget(s, "__scripts") or {}); s.__scripts[ev] = fn end end
        if k == "HookScript" then return function() end end
        if k == "RegisterEvent" then return function(s, e) rawset(s, "__events", rawget(s, "__events") or {}); s.__events[e] = true end end
        if k == "CreateFontString" or k == "CreateTexture" then return function(owner) local sub = proxy("sub"); rawset(sub, "__owner", owner); return sub end end
        if k == "SetFontString" then return function() end end
        -- word wrap is off unless the font string asks for it (claim C166), so the stub records what was asked for
        if k == "SetWordWrap" then return function(s, v) rawset(s, "__wrap", v) end end
        -- like the game: a texture or text with no point is never drawn, so the stub counts the points a region was given;
        -- SetAtlas, SetTexture and SetPoint answer nothing (the 1.3.146 arrow took "answers nothing" for "failed" and never drew)
        if k == "SetPoint" or k == "SetAllPoints" then return function(s) rawset(s, "__points", (rawget(s, "__points") or 0) + 1) end end
        if k == "SetBlendMode" then return function(s, v) rawset(s, "__blend", v) end end
        if k == "SetAlpha" then return function(s, v) rawset(s, "__alpha", v) end end
        -- SetAtlas answers nothing; GetAtlas reads back what was set, and nothing when the atlas is not in the client (as the game does)
        if k == "SetAtlas" then return function(s, v) if not rawget(_G, "__noAtlas") then rawset(s, "__art", v); rawset(s, "__atlas", v) end end end
        if k == "GetAtlas" then return function(s) return rawget(s, "__atlas") end end
        if k == "SetTexture" then return function(s, v) rawset(s, "__art", v); rawset(s, "__atlas", nil) end end
        return function() return proxy("ret") end
    end
    setmetatable(t, mt)
    isProxy[t] = true
    return t
end
local frames = {}
function CreateFrame(kind, name, parent, tmpl)
    local f = proxy(name or "anon")
    rawset(f, "__kind", kind)
    if name then _G[name] = f end
    frames[#frames + 1] = f
    return f
end
_G.__frames = frames
UIParent = proxy("UIParent")
GameMenuFrame = proxy("GameMenuFrame")
GameMenuFrame.InitButtons = function() end
GameMenuFrame.buttonPool = { EnumerateActive = function() return function() return nil end end }
DEFAULT_CHAT_FRAME = { AddMessage = function(_, m) calls.chat = (calls.chat or "") .. m .. "\n" end }
function wipe(t) for k in pairs(t) do t[k] = nil end return t end
function hooksecurefunc(obj, name, fn) calls.hooks[#calls.hooks + 1] = name end
C_Timer = { After = function(_, fn) calls.timers = (calls.timers or {}); table.insert(calls.timers, fn) end }
C_Texture = { GetAtlasInfo = function(n) return {} end }
C_GamePad = {
    GetActiveDeviceID = function() return 1 end,
    GetAllDeviceIDs = function() return { 1 } end,
    GetDeviceRawState = function(id) return { name = _G.__padname or "DualSense Wireless Controller", vendorID = 1356, productID = 3302 } end,
    GetDeviceMappedState = function() return { buttons = {} } end,
    ButtonIndexToBinding = function() return "PAD1" end,
}
UnitGUID = function() return "Player-1-ABC" end
InCombatLockdown = function() return false end
GetTime = function() return 0 end
GetCVar = function(n) return calls.cvars[n] or "0" end
SetCVar = function(n, v) calls.cvars[n] = v end
SetBinding = function(k, a) calls.binds[k] = a end
GetBindingKey = function() return nil end
GetBindingAction = function(k) return calls.binds[k] or "" end
GetNumBindings = function() return 4 end
GetBinding = function(i)
    -- the last one has no category at all, as some of the game's bindings really do (they belong to "Other")
    local t = { { "ACTIONBUTTON1", "ACTIONBAR" }, { "JUMP", "MOVEMENT" }, { "TOGGLEWORLDMAP", "INTERFACE" }, { "SOMEOTHER", nil } }
    return t[i][1], t[i][2]
end
SaveBindings = function() calls.saved = calls.saved + 1 end
GetCurrentBindingSet = function() return 2 end
SlashCmdList = {}
UISpecialFrames = {}
StaticPopupDialogs = {}
function StaticPopup_Show(which, a) calls.popups[#calls.popups + 1] = which .. ":" .. tostring(a) end
YES, NO = "Yes", "No"
CanAutoSetGamePadCursorControl = function() return true end
SetGamePadCursorControl = function() end
GetCursorPosition = function() return 100, 100 end
SetCursorPosition = function() end
SetOverrideBindingClick = function(owner, prio, key) calls.overrides[key] = true end
RegisterStateDriver = function(f, state, cond) calls.driver = state .. ':' .. cond end
ClearOverrideBindings = function() calls.overrides = {} end
PlaySound = function() end
SOUNDKIT = { IG_MAINMENU_OPTION = 1 }
HideUIPanel = function() end
GAMEMENU_OPTIONS = "Options"
-- the game's own button strings
KEY_PAD1_LTR = "|A:Gamepad_Ltr_A_64:24:24|a"
KEY_PAD1_SHP = "|A:Gamepad_Shp_Cross_64:24:24|a"
KEY_PAD1_REV = "|A:Gamepad_Rev_B_64:24:24|a"
KEY_PAD1 = "|A:Gamepad_Gen_1_64:24:24|a"
BINDING_NAME_JUMP = "Jump"
BINDING_HEADER_ACTIONBAR = "Action Bar 1"
BINDING_HEADER_MOVEMENT = "Movement"
BINDING_HEADER_INTERFACE = "Interface"
BINDING_HEADER_OTHER = "Other"

----------------------------------------------------------------------
-- Frames with real geometry
----------------------------------------------------------------------
local ALL = {}
_G.__all = ALL
local M = {}
local function new(kind, parent, tmpl)
    local o = { kind = kind, parent = parent, tmpl = tmpl, points = {}, kids = {}, shown = true, alpha = 1, scripts = {}, w = nil, h = nil, order = #ALL + 1 }
    ALL[#ALL + 1] = o
    if type(parent) == "table" and parent.kids then parent.kids[#parent.kids + 1] = o end
    return setmetatable(o, { __index = function(t, k) if M[k] then return M[k] end if type(k) == "string" and k:match("^[A-Z]") and not k:match("^Inset$") and not k:match("^CloseButton$") and not k:match("Active$") then return function() end end end })
end
_G.__new = new
function M:SetSize(w, h) self.w, self.h = w, h end
function M:SetWidth(w) self.w = w; if self.kind == "fs" then self.fixedW = w end end
function M:SetHeight(h) self.h = h end
function M:SetPoint(p, rel, rp, x, y)
    if type(rel) == "number" then x, y, rel, rp = rel, rp, nil, nil end
    if type(rel) == "string" then rel, rp, x, y = nil, rel, rp, x end
    self.points[#self.points + 1] = { p, rel or self.parent, rp or p, x or 0, y or 0 }
end
function M:SetAllPoints(r) r = r or self.parent; self.points = { { "TOPLEFT", r, "TOPLEFT", 0, 0 }, { "BOTTOMRIGHT", r, "BOTTOMRIGHT", 0, 0 } } end
function M:ClearAllPoints() self.points = {} end
function M:Show() if not self.shown then self.shown = true; local s = self.scripts.OnShow; if s then s(self) end end end
function M:Hide() if self.shown then self.shown = false; local s = self.scripts.OnHide; if s then s(self) end end end
function M:SetShown(v) if v then self:Show() else self:Hide() end end
function M:IsShown() return self.shown end
function M:IsVisible() local o = self; while type(o) == "table" and o.kids do if not o.shown then return false end o = o.parent end return true end
function M:SetAlpha(a) self.alpha = a end
function M:GetAlpha() return self.alpha end
function M:SetScale(s) self.scale = s end
function M:GetScale() return self.scale or 1 end
function M:GetEffectiveScale() return 1 end
function M:SetScript(e, f) self.scripts[e] = f end
function M:GetScript(e) return self.scripts[e] end
function M:HookScript(e, f) local old = self.scripts[e]; self.scripts[e] = old and function(...) old(...); f(...) end or f end
function M:RegisterEvent(e) self.events = self.events or {}; self.events[e] = true end
function M:RegisterUnitEvent(e, a, b) self.events = self.events or {}; self.events[e] = true; self.units = { a, b } end
function M:UnregisterEvent(e) if self.events then self.events[e] = nil end end
function M:UnregisterAllEvents() self.events = nil end
function M:GetNumPoints() return #self.points end
function M:GetPoint(i) local p = self.points[i or 1]; if p then return p[1], p[2], p[3], p[4], p[5] end end
function M:GetChildren() local t = {}; for _, k in ipairs(self.kids) do if k.kind ~= "tex" and k.kind ~= "fs" and k.kind ~= "line" then t[#t + 1] = k end end return unpack(t) end
function M:GetRegions() local t = {}; for _, k in ipairs(self.kids) do if k.kind == "tex" or k.kind == "fs" or k.kind == "line" then t[#t + 1] = k end end return unpack(t) end
function M:SetParent(p) if self.parent and self.parent.kids then for i, k in ipairs(self.parent.kids) do if k == self then table.remove(self.parent.kids, i); break end end end self.parent = p; if p and p.kids then p.kids[#p.kids + 1] = self end end
function M:SetChecked(v) self.checked = v and true or false end
function M:GetChecked() return self.checked end
function M:GetObjectType() return self.kind == "tex" and "Texture" or self.kind == "fs" and "FontString" or self.kind end
function M:SetHighlightTexture() if not self.hlTex then self.hlTex = self:CreateTexture(nil, "HIGHLIGHT") end end
function M:GetHighlightTexture() return self.hlTex end
function M:SetNormalFontObject(f) self.fs = self.fs or __new("fs", self); self.fs.font = f; if #self.fs.points == 0 then self.fs:SetPoint("CENTER"); self.fs.justify = "CENTER" end end
function M:CreateLine(_, layer) local o = __new("line", self); o.layer = layer or "ARTWORK"; return o end
function M:SetStartPoint(p, rel, x, y) self.p1 = { p, rel or self.parent, x or 0, y or 0 } end
function M:SetEndPoint(p, rel, x, y) self.p2 = { p, rel or self.parent, x or 0, y or 0 } end
function M:SetClipsChildren(v) self.clips = v end
function M:IsMouseEnabled() return true end
function M:SetMinMaxValues(a, b) self.min, self.max = a, b end
function M:SetValue(v) self.val = v end
function M:GetValue() return self.val or 0 end
function M:SetTexCoord() end
function M:CreateMaskTexture(_, layer) local o = self:CreateTexture(nil, layer); o.isMask = true; return o end
function M:SetStatusBarTexture() if not self.sbTex then self.sbTex = self:CreateTexture(nil, "ARTWORK") end end
function M:GetStatusBarTexture() self:SetStatusBarTexture(); return self.sbTex end
function M:GetFont() return "font", 12, "" end
function M:GetFontObject() return self.font end
function M:GetFrameStrata() return self.strata or "MEDIUM" end
function M:GetStringHeight() return (select(2, __measure(self.text or "", self.font or "GameFontNormal", self.fixedW))) end
function M:GetSize() return self:GetWidth(), self:GetHeight() end
function M:Click(b) if self.scripts.OnClick then self.scripts.OnClick(self, b or "LeftButton") end end
function M:SetText(t) if self.kind == "fs" then self.text = t else self.fs = self.fs or new("fs", self); self.fs.text = t; self.fs.font = self.fs.font or "GameFontNormal"; if #self.fs.points == 0 then self.fs:SetPoint("CENTER"); self.fs.justify = "CENTER" end end end
function M:GetText() if self.kind == "fs" then return self.text end return self.fs and self.fs.text end
function M:GetFontString() self.fs = self.fs or new("fs", self); return self.fs end
function M:SetFontString(f) self.fs = f end
function M:SetFormattedText(f, ...) self:SetText(f:format(...)) end
function M:SetTextColor(r, g, b) self.col = { r, g, b } end
function M:SetJustifyH(j) self.justify = j end
function M:SetWordWrap(v) self.wrap = v end
function M:GetStringWidth() return __measure(self.text or "", self.font or "GameFontNormal") end
function M:GetTextWidth() return self.fs and self.fs:GetStringWidth() or 0 end
function M:SetColorTexture(r, g, b, a) self.fill = { r, g, b, a or 1 } end
function M:SetTexture(t) self.tex = t end
function M:SetAtlas(t) self.tex = t end
function M:SetRotation(r) self.rot = r end
function M:SetBlendMode(b) self.blend = b end
function M:SetVertexColor(r, g, b, a) self.vc = { r, g, b, a or 1 } end
function M:CreateTexture(_, layer, _, sub) local o = new("tex", self); o.layer = layer or "ARTWORK"; o.sub = sub or 0; return o end
function M:CreateFontString(_, layer, font) local o = new("fs", self); o.layer = layer or "OVERLAY"; o.font = font; return o end
function M:SetScrollChild(c) self.child = c; c.parent = self; c.isChild = true; if #c.points == 0 then c.points = { { "TOPLEFT", self, "TOPLEFT", 0, 0 } } end; self.kids[#self.kids + 1] = c end
function M:SetVerticalScroll(v) self.vs = v end
function M:GetVerticalScroll() return self.vs or 0 end
function M:GetVerticalScrollRange() local h = self.child and self.child.h or 0; return math.max(0, h - (self:GetHeight() or 0)) end
function M:LockHighlight() self.lock = true end
function M:UnlockHighlight() self.lock = false end
function M:SetButtonState(s) self.state = s end
function M:SetEnabled(v) self.disabled = not v end
function M:Enable() self.disabled = nil end
function M:Disable() self.disabled = true end
function M:IsEnabled() return not self.disabled end
function M:GetParent() return self.parent end
function M:GetName() return self.name end
function M:SetFrameStrata(s) self.strata = s end
function M:SetFrameLevel(l) self.level = l end
function M:GetFrameLevel() return self.level or 1 end
function M:IsForbidden() return false end
function M:IsObjectType(t) return self.kind == t end
function M:SetAttribute() end
function M:SetTitle(t) self.title = t end
local HX = { LEFT = 0, TOPLEFT = 0, BOTTOMLEFT = 0, RIGHT = 1, TOPRIGHT = 1, BOTTOMRIGHT = 1 }
local HY = { TOP = 1, TOPLEFT = 1, TOPRIGHT = 1, BOTTOM = 0, BOTTOMLEFT = 0, BOTTOMRIGHT = 0 }
local function fx(p) return HX[p] or 0.5 end
local function fy(p) return HY[p] or 0.5 end
-- left, bottom, width, height in screen units
function __rect(o, d)
    d = d or 0
    if d > 40 then error("loop") end
    if o == UIParent then return 0, 0, 1365, 768 end
    local s = o.scale or 1
    local w, h = o.w, o.h
    if o.kind == "fs" then
        w = o.fixedW or __measure(o.text or "", o.font or "GameFontNormal")
        h = select(2, __measure(o.text or "", o.font or "GameFontNormal", (o.wrap ~= false) and o.fixedW or nil))
    end
    local X, Y = {}, {}
    for _, p in ipairs(o.points) do
        local rl, rb, rw, rh = __rect(p[2], d + 1)
        X[#X + 1] = { fx(p[1]), rl + rw * fx(p[3]) + p[4] * s }
        Y[#Y + 1] = { fy(p[1]), rb + rh * fy(p[3]) + p[5] * s }
    end
    local function solve(L, size)
        if #L == 0 then return 0, size or 0 end
        for i = 2, #L do if L[i][1] ~= L[1][1] then size = (L[i][2] - L[1][2]) / (L[i][1] - L[1][1]); break end end
        size = size or 0
        return L[1][2] - L[1][1] * size, size
    end
    local l, ww = solve(X, w and w * s)
    local b, hh = solve(Y, h and h * s)
    if o.isChild and o.parent.vs then b = b + o.parent.vs end
    return l, b, ww, hh
end
function M:GetRect() return __rect(self) end
function M:GetWidth() local _, _, w = __rect(self); return w end
function M:GetHeight() local _, _, _, h = __rect(self); return h end
function M:GetCenter() local l, b, w, h = __rect(self); return l + w / 2, b + h / 2 end
function M:GetLeft() return (__rect(self)) end
function M:GetRight() local l, _, w = __rect(self); return l + w end
function M:GetTop() local _, b, _, h = __rect(self); return b + h end
function M:GetBottom() local _, b = __rect(self); return b end
UIParent = new("Frame", nil); UIParent.w, UIParent.h = 1365, 768
CreateFrame = function(kind, name, parent, tmpl)
    local o = new(kind, parent or UIParent, tmpl)
    o.name = name
    if name then _G[name] = o end
    if tmpl == "PanelTopTabButtonTemplate" then o.h = 32; o.LeftActive = true
    elseif tmpl == "ButtonFrameTemplate" then
        o.Inset = new("Frame", o, "InsetFrameTemplate"); o.Inset:SetPoint("TOPLEFT", 4, -60); o.Inset:SetPoint("BOTTOMRIGHT", -6, 26)
        o.CloseButton = new("Button", o, "UIPanelCloseButton"); o.CloseButton:SetSize(24, 24); o.CloseButton:SetPoint("TOPRIGHT", 1, 0)
    elseif tmpl == "UIPanelScrollFrameTemplate" then o.bar = true end
    return o
end
PanelTemplates_TabResize = function(t, pad) t.w = t:GetTextWidth() + 20 + (pad or 0) end
PanelTemplates_SelectTab = function(t) t.sel = true; t.disabled = true end
PanelTemplates_DeselectTab = function(t) t.sel = false; t.disabled = nil end

----------------------------------------------------------------------
-- More of the game that Ubermoc UI asks for
----------------------------------------------------------------------
strtrim=function(s) return (s:gsub('^%s+',''):gsub('%s+$','')) end
strsplit=function(d,s,n) local a,b=s:match('^(.-)'..d..'(.*)$'); if a then return a,b end return s end
tinsert=table.insert WorldFrame=UIParent Minimap=CreateFrame('Frame','Minimap') MinimapCluster=CreateFrame('Frame','MinimapCluster') GameTooltip=CreateFrame('Frame','GameTooltip') UnitClass=function() return 'Rogue','ROGUE',4 end UnitExists=function() return false end UnitName=function() return 'X' end UnitFactionGroup=function() return 'Alliance' end RAID_CLASS_COLORS={ROGUE={r=1,g=.96,b=.41}} C_AddOns={IsAddOnLoaded=function() return false end} Enum={} UnitPowerType=function() return 3 end UnitLevel=function() return 10 end
UnregisterStateDriver = UnregisterStateDriver or function() end
RegisterStateDriver = RegisterStateDriver or function() end
RegisterUnitWatch = function() end UnregisterUnitWatch = function() end
IsInRaid = function() return false end
UnitIsDeadOrGhost = function() return false end UnitIsConnected = function() return true end
UnitReaction = function() return 5 end UnitCanAttack = function() return false end UnitIsPlayer = function() return true end UnitGroupRolesAssigned = function() return "NONE" end
UnitInRange = function() return true, true end UnitCastingInfo = function() end UnitChannelInfo = function() end SetPortraitTexture = function() end
UnitAffectingCombat = function() return false end UnitIsAFK = function() return false end IsMounted = function() return false end
IsResting = function() return false end IsInInstance = function() return false, "none" end GetUnitSpeed = function() return 0 end IsFalling = function() return false end
UnitInVehicle = function() return false end UnitOnTaxi = function() return false end IsIndoors = function() return false end
IsFlying = function() return false end IsSwimming = function() return false end IsStealthed = function() return false end UnitExists = UnitExists
IsInGroup = function() return false end
C_CVar = { GetCVar = function(n) return GetCVar(n) end, SetCVar = function(n, v) return SetCVar(n, v) end }
C_Spell = { GetSpellName = function() end, GetSpellInfo = function() end, GetSpellTexture = function() end, IsSpellPassive = function() return false end }
