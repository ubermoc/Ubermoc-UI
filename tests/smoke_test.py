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
