"""Loads Ubermoc UI into the stand-in game (fake_game.lua) in Lua 5.1. Needs: pip install lupa"""
import os
from lupa.lua51 import LuaRuntime
HERE = os.path.dirname(os.path.abspath(__file__))
ADDON = os.path.join(HERE, "..", "UbermocUI")
SIZES = {"GameFontNormalHuge": 20, "GameFontNormalLarge": 16, "GameFontHighlightLarge": 16, "GameFontNormalSmall": 10,
         "GameFontHighlightSmall": 10, "GameFontDisableSmall": 10}

def files():
    toc = open(os.path.join(ADDON, "UbermocUI.toc"), encoding="utf-8").read().splitlines()
    return [l.strip() for l in toc if l.strip().endswith(".lua") and not l.startswith("#")]

def plain_width(text, font, width=None):
    """A rough text size (the real fonts are not here): about half the font size for each letter."""
    import re
    size = SIZES.get(font, 12)
    t = re.sub(r"\|c[0-9a-fA-F]{8}|\|r", "", text)
    pics = len(re.findall(r"\|A:.*?\|a", t))
    t = re.sub(r"\|A:.*?\|a", "", t)
    w = len(t) * size * 0.56 + pics * 22
    lines = 1 if not width else max(1, int(w // width) + 1)
    return (min(w, width) if width else w), lines * size * 1.25

def boot(measure=plain_width, addon=ADDON):
    lua = LuaRuntime(unpack_returned_tuples=True)
    lua.globals()["__measure"] = measure
    lua.execute(open(os.path.join(HERE, "fake_game.lua"), encoding="utf-8").read())
    ns, problems = lua.eval("{}"), []
    load = lua.eval("function(s, n) local f, e = loadstring(s, n); if not f then error(e) end return f end")
    for f in files():
        fn = load(open(os.path.join(addon, f), encoding="utf-8").read(), "@" + f)
        try: fn("UbermocUI", ns)
        except Exception as e: problems.append("%s: %s" % (f, str(e).split("stack traceback")[0].strip()))
    lua.execute("""
    function fire(event, ...)
        local errs = {}
        for i = 1, #__all do
            local f = __all[i]
            local on = f.scripts.OnEvent
            if on and f.events and f.events[event] then local ok, e = pcall(on, f, event, ...); if not ok then errs[#errs + 1] = tostring(e) end end
        end
        return table.concat(errs, "\\n")
    end
    function timers() local t = __calls.timers or {}; __calls.timers = {}; for _, f in ipairs(t) do pcall(f) end end
    function find(text) for i = #__all, 1, -1 do local f = __all[i]; if f.kind == "Button" and f.fs and f.fs.text == text then return f end end end
    function tick(dt) for i = 1, #__all do local f = __all[i]; local s = f.scripts.OnUpdate; if s and f:IsVisible() then pcall(s, f, dt) end end end
    """)
    return lua, problems
