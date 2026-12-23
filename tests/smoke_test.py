#!/usr/bin/env python3
"""Offline test for Ubermoc UI: loads every file into a stand-in game and exercises what can be checked without the real one.
Run: python3 tests/smoke_test.py     (needs: pip install lupa). It ends with ALL TESTS PASSED.
It cannot tell how things look in the game, or whether the game accepts a call."""
import os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from boot import boot, files, ADDON

def ok(what): print("OK  " + what)

lua, problems = boot()
X, E = lua.execute, lua.eval
assert not problems, "\n".join(problems)
ok("every file loads (%d)" % len(files()))

# The game's settings and events, enough to log in with a controller
X("""
Enum.BindingSet = { Default = 0, Account = 1, Character = 2 }
CV = { GamePadEnable = "1", GamePadCursorAutoEnable = "1", GamePadEmulateShift = "PADPADDLE1", GamePadEmulateCtrl = "PADPADDLE3", GamePadEmulateAlt = "NONE",
       GamePadCursorLeftClick = "PADRTRIGGER", GamePadCursorRightClick = "PADRSHOULDER", GamePadShowPrompts = "0" }
GetCVar = function(n) return CV[n] end
SetCVar = function(n, v) if LOCKED and n:find("Click") then error("locked") end CV[n] = tostring(v) end
GetCVarBool = function(n) return CV[n] == "1" end
ConsoleGetAllCommands = function() local t = { { command = "cameraDistance" } }; for k in pairs(CV) do t[#t + 1] = { command = k } end return t end
COMBAT = false
InCombatLockdown = function() return COMBAT end
NOW = 100
GetTime = function() return NOW end
UnitGUID = function() return "Player-1" end
SAID = {}
print = function(...) SAID[#SAID + 1] = tostring((...)) end
UbermocUIDB = nil
""")
errs = E('fire("ADDON_LOADED", "UbermocUI")') + E('fire("PLAYER_LOGIN")') + E('fire("PLAYER_ENTERING_WORLD", true, false)')
X("timers() timers()")
said = [m for m in E("table.concat(SAID, '\\n')").split("\n") if "failed" in m or "error" in m]
assert not errs and not said, errs + "\n" + "\n".join(said)
ok("logging in raises no error")

# Controller kinds
c = E("UbermocUIAPI.classifyPad")
for name, vendor, product, want in [("Xbox Wireless Controller", 1118, None, "xbox"), ("Xbox Wireless Controller", None, None, "xbox"), ("Wireless Controller", 1118, None, "xbox"),
        ("Wireless Controller", 1356, 1476, "ps5"), ("DualSense Wireless Controller", 1356, 3302, "ps5"), ("PLAYSTATION(R)3 Controller", 1356, 616, "ps3"),
        ("Pro Controller", 1406, None, "switch"), ("evdev Controller (XBOX 360 For Windows)", 10462, None, "steam"), ("Something else", None, None, None)]:
    assert c(name, vendor, product) == want, (name, vendor, c(name, vendor, product))
ok("controllers are told apart by maker first")

# The game's gamepad settings are found, the right stick switch works, and the game's own controller interface is left alone
n = E("#UbermocUIAPI.padCVars()"); assert n >= 8, n
X("UbermocUIAPI.applyPadCursor(false)"); assert E("CV.GamePadCursorAutoEnable") == "0"
X("UbermocUIAPI.applyPadCursor(true)"); assert E("CV.GamePadCursorAutoEnable") == "1"
assert E("CV.GamePadShowPrompts") == "0", "the game's own controller interface must stay as the player has it"
ok("right stick moves the mouse: the switch reaches the game's setting, and only that one")

# Both ways to reset the key binds load the game's defaults and save them
X("LOG = {} LoadBindings = function(s) LOG[#LOG + 1] = 'load ' .. s end SaveBindings = function(s) LOG[#LOG + 1] = 'save ' .. s end GetCurrentBindingSet = function() return 2 end")
X("UbermocUIAPI.loadDefaultBinds()"); assert E("table.concat(LOG, ',')") == "load 0,save 2"
src = open(os.path.join(ADDON, "Main.lua"), encoding="utf-8").read()
assert "UbermocUIAPI.loadDefaultBinds()" in src
ok("resetting the key binds loads the game's defaults")

# A fight starts while a window is open: the game cursor's click buttons come back before settings are locked
X("""
UbermocUIDB.extras = UbermocUIDB.extras or {}
UbermocUIDB.extras.cursor = { on = true, clickBackup = { left = "PADRTRIGGER", right = "PADRSHOULDER" } }
CV.GamePadCursorLeftClick, CV.GamePadCursorRightClick = "NONE", "NONE"
fire("PLAYER_REGEN_DISABLED")
""")
assert E("CV.GamePadCursorLeftClick .. CV.GamePadCursorRightClick") == "PADRTRIGGERPADRSHOULDER"
ok("cursor clicks are given back when a fight starts")

# The list of open windows: right, and no new tables while nothing changes
X("""
UISpecialFrames = { "GameWin", "UbermocOwn" }
GameWin = CreateFrame("Frame", "GameWin"); UbermocOwn = CreateFrame("Frame", "UbermocOwn")
GameMenuFrame = nil
local P = UbermocUIAPI.padCursor
A1 = #P.OpenWindows(); T1 = P.OpenWindows(); T2 = P.OpenWindows(); GameWin:Hide(); A2 = #P.OpenWindows(); GameWin:Show(); A3 = #P.OpenWindows()
collectgarbage() collectgarbage("stop") local g = collectgarbage("count")
for i = 1, 2000 do P.WindowOpen() end
GARBAGE = collectgarbage("count") - g collectgarbage("restart")
GameWin:Hide() UISpecialFrames = {}
""")
assert (E("A1"), E("A2"), E("A3"), E("T1 == T2")) == (1, 0, 1, True) and E("GARBAGE") < 5, (E("A1"), E("A2"), E("A3"), E("GARBAGE"))
ok("the window list is one table used again and again")

# Combat log lines do not reveal a faded chat
i = src.index("hookChatFrames = function()"); assert "i ~= 2" in src[i:i + 700]
ok("combat log lines do not open the chat")

# Floating frames: a unit's health change draws that unit only
X("""
UnitExists = function(u) return u == "player" or u == "party1" or u == "party2" end
IsInGroup = function() return true end
UnitIsUnit = function(a, b) return a == b end
DRAWN = {}
UnitHealth = function(u) DRAWN[u] = (DRAWN[u] or 0) + 1; return 50 end
UnitHealthMax = function() return 100 end
UnitPower = function() return 1 end UnitPowerMax = function() return 2 end
local d = UbermocUIDB.targetframe or UbermocUIDB.floatframe
""")
key = re.search(r"UbermocUIDB\.(\w+)", open(os.path.join(ADDON, "TargetFrame.lua"), encoding="utf-8").read().split("local function DB()", 1)[1]).group(1)
X("UbermocUIDB.%s = UbermocUIDB.%s or {} UbermocUIDB.%s.playerFloat = true UbermocUIDB.%s.partyFloat = true UbermocUIAPI.targetFrameRefresh()" % ((key,) * 4))
first = E("(DRAWN.player or 0) > 0 and (DRAWN.party1 or 0) > 0 and (DRAWN.party2 or 0) > 0")
X("DRAWN = {}")
X("""for i = 1, #__all do local f = __all[i]; if f.units and f.units[1] == "party1" and f.scripts.OnEvent then f.scripts.OnEvent(f, "UNIT_HEALTH", "party1") end end
UbermocUIAPI.targetFrameDrawChanged()""")
assert first and E("(DRAWN.party1 or 0) > 0 and not DRAWN.party2 and not DRAWN.player"), (first, dict(E("DRAWN")))
ok("floating frames: a change draws that unit only")

# The settings window opens, and every page of it can be shown
X("SAID = {} UbermocUIAPI.openWindow()")
X("""PAGES, BROKEN = {}, {}
for _, g in ipairs(UbermocUIAPI.NAV) do for _, k in ipairs(g[2]) do
    if UbermocUIAPI.pages[k] then
        PAGES[#PAGES + 1] = k
        local okP, e = pcall(UbermocUIAPI.showPage, k)
        if not okP then BROKEN[#BROKEN + 1] = k .. ": " .. tostring(e) end
        local c = UbermocUIAPI.pages[k].composite
        if c then for i = 1, #c.tabs do okP, e = pcall(c.select, i); if not okP then BROKEN[#BROKEN + 1] = k .. " tab " .. i .. ": " .. tostring(e) end end end
    else BROKEN[#BROKEN + 1] = k .. " is in the list but has no page" end
end end
for _, l in ipairs(SAID) do if l:find("failed") then BROKEN[#BROKEN + 1] = l end end""")
assert E("#BROKEN") == 0, E("table.concat(BROKEN, '\\n')")
ok("every settings page opens (%d)" % E("#PAGES"))

# The Buttons page: one held layer at a time, every button has a label, A picks an action, X clears it
X("""
__padname = "Steam Controller"
GetBindingAction = function(k) return __calls.binds[k] or "" end
SetBinding = function(k, a) __calls.binds[k] = a end
UbermocUIDB.controller = UbermocUIDB.controller or {} UbermocUIDB.controller.layout = "steam"
UbermocUIAPI.showPage("controller")
function layerTo(p) for _, f in ipairs(__all) do if rawget(f, "prefix") == p and rawget(f, "ubTab") then f:Click() return true end end end
function pills() local t = {} for _, f in ipairs(__all) do if rawget(f, "line2") and rawget(f, "act") and f:IsVisible() then t[#t + 1] = f end end return t end
function pillWith(text) for _, p in ipairs(pills()) do if (p.act.text or ""):find(text, 1, true) then return p end end end
PICKER = nil for _, f in ipairs(__all) do if rawget(f, "open") and f.kind == "Frame" and f.strata == "DIALOG" then PICKER = f end end
__calls.binds = { PAD1 = "JUMP", ["SHIFT-PAD1"] = "TOGGLEWORLDMAP", PAD2 = "SOMETHING" }
layerTo("")""")
assert E("#pills()") >= 18 and E("pillWith('Jump') ~= nil and pillWith('TOGGLEWORLDMAP') == nil"), E("#pills()")
X("SetCVar('GamePadEmulateShift', 'PADPADDLE1') layerTo('') layerTo('SHIFT-')")
assert E("pillWith('Jump') == nil and pillWith('TOGGLEWORLDMAP') ~= nil and pillWith('Held for more') ~= nil")
X("pillWith('TOGGLEWORLDMAP'):Click('LeftButton')"); assert E("PICKER ~= nil and PICKER:IsShown()")
X("for _, f in ipairs(__all) do local t = f.kind == 'Button' and f:IsVisible() and (rawget(f, 'text') or f.fs) if type(t) == 'table' and t.text == 'Nothing (clear it)' then CLEAR = f end end CLEAR:Click()")
assert E("__calls.binds['SHIFT-PAD1'] == nil and __calls.binds.PAD1 == 'JUMP' and not PICKER:IsShown()")
X("layerTo('') pillWith('Jump'):Click('LeftButton') C_GamePad.IsEnabled = function() return true end local _, go = debug.getupvalue(UbermocUIAPI.cursorActivate, 1) ACT, WHY = go(true) UbermocUI_CursorBack()"); assert E('ACT'), E('WHY')
assert E("not PICKER:IsShown() and UbermocUIAPI.win:IsShown()")
X("layerTo('') pillWith('Jump'):Click('RightButton')"); assert E("__calls.binds.PAD1 == nil and not PICKER:IsShown()")
ok("Buttons page: a layer at a time, A picks, X clears")

# No label sits on another, and none runs off the page
X("""CLASH = nil local P = pills()
for i, a in ipairs(P) do local l, b, w, h = __rect(a)
    for j = i + 1, #P do local l2, b2, w2, h2 = __rect(P[j]); if l < l2 + w2 and l2 < l + w and b < b2 + h2 and b2 < b + h then CLASH = i .. "/" .. j end end end""")
assert E("CLASH") is None, E("CLASH")
ok("Buttons page: the labels do not overlap")

# A rebuild can be taken back, once, and a second rebuild does not lose the binds from before the first
X("GetCVar = function(n) return __calls.cvars[n] or '0' end SetCVar = function(n, v) __calls.cvars[n] = v end")
X("""__calls.binds = { PAD1 = "MYOWN", ["CTRL-PAD2"] = "MINETOO" } SetCVar("GamePadEmulateShift", "PADLTRIGGER")
R1 = UbermocUIAPI.rebuildBinds(true) MID = __calls.binds.PAD1 CV = GetCVar("GamePadEmulateShift") UbermocUIAPI.rebuildBinds(true)
CAN = UbermocUIAPI.canUndoRebuild() BACK = UbermocUIAPI.undoRebuild()""")
assert E("R1 and CAN and BACK and MID ~= 'MYOWN' and CV ~= 'PADLTRIGGER'"), (E("R1"), E("CAN"), E("BACK"), E("MID"), E("CV"))
assert E("__calls.binds.PAD1 == 'MYOWN' and __calls.binds['CTRL-PAD2'] == 'MINETOO' and GetCVar('GamePadEmulateShift') == 'PADLTRIGGER' and not UbermocUIAPI.canUndoRebuild()")
left = E("(function() local n = 0 for k, v in pairs(__calls.binds) do if v then n = n + 1 end end return n end)()")
assert left == 2, left
ok("a rebuild of the binds can be undone")

# Button pictures are the game's own, in the controller's style; a name in brackets when the game has none
assert E("UbermocUIAPI.padGlyph('PAD1', 18)") == "|A:Gamepad_Ltr_A_64:18:18|a" and "[" in E("UbermocUIAPI.padGlyph('PAD2')")
ok("button pictures")

# The pointer switches on the Interact page do what /ubcursor did
X("UbermocUIAPI.showPage('interact') for _, f in ipairs(__all) do if rawget(f, 'ubTab') and f:IsVisible() and type(f.text) == 'table' and f.text.text == 'Interface Cursor' then f:Click() end end")
X("""function check(start) for _, f in ipairs(__all) do if f.kind == "CheckButton" then local l = rawget(f, "label") or rawget(f, "text") or rawget(f, "Text")
    if type(l) == "table" and (l.text or ""):find(start, 1, true) then return f end end end end
A, B = check("Use the drawn pointer in the game"), check("Close windows when a fight")""")
assert E("A ~= nil and B ~= nil")
X("A:SetChecked(true) A:Click() B:SetChecked(true) B:Click() S1 = not UbermocUIAPI.padCursor.engineChosen() S2 = UbermocUIAPI.padCursor.closeOnCombat() A:SetChecked(false) A:Click() B:SetChecked(false) B:Click()")
assert E("S1 == true and S2 == true and UbermocUIAPI.padCursor.engineChosen() and not UbermocUIAPI.padCursor.closeOnCombat()"), (E("S1"), E("S2"))
ok("cursor switches on the Interact page")

# The Fading page lists only the situations that are set; a new one is added from the others
X("""UbermocUIDB.elements.minimap = { combat = 1, mounted = 0.5 } UbermocUIAPI.showPage("fading")
function words(f) local x = rawget(f, "text") or f.fs; return type(x) == "table" and type(x.text) == "string" and x.text or "" end
function press(t) for _, f in ipairs(__all) do if (f.kind == "Button" or f.kind == "CheckButton") and f:IsVisible() and words(f):find(t, 1, true) == 1 then f:Click() return true end end error("no button " .. t) end
function listed() local n = 0 for _, f in ipairs(__all) do if rawget(f, "sl") and rawget(f, "cb") and f:IsVisible() then n = n + 1 end end return n end
press("Rules") press("+ Minimap") press("Minimap") N1 = listed() press("Add another") N2 = listed()
for _, f in ipairs(__all) do if rawget(f, "sl") and rawget(f, "cb") and f:IsVisible() then f.cb:SetChecked(true) f.cb:Click() break end end N3 = listed()""")
assert (E("N1"), E("N1 + N2"), E("N3")) == (2, 11, 3), (E("N1"), E("N2"), E("N3"))
ok("Fading page: only what is set, and a button to add")

# Nothing of ours is written on a frame: notes live in UbermocUIAPI.note
bad = []
for f in files():
    for n, l in enumerate(open(os.path.join(ADDON, f), encoding="utf-8").read().split("\n"), 1):
        for m in re.finditer(r"(\S*?)\.ubermoc[A-Z]\w*", l.split("--")[0]):
            if not m.group(1).endswith("]") or "note[" not in l: bad.append("%s:%d %s" % (f, n, l.strip()[:90]))
assert not bad, "\n".join(bad)
X("F = {} UbermocUIAPI.note[F].x = 1"); assert E("UbermocUIAPI.note[F].x == 1 and next(F) == nil")
ok("notes about the game's frames are kept in our own table")

print("ALL TESTS PASSED")
