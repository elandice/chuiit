"""Checks the generated mod against a HoI4 install. The game itself is not started.

python verify.py ["path to Hearts of Iron IV" ["path to the mod folder in Documents"]]

Exit code 1 if anything in the mod does not exist in the game, or if an installed mod has a file
or a name that this mod also has. Run gen.py first.

It also repeats the checks with each installed mod loaded on top of the game and prints, as warnings,
what that mod takes away (a sprite, an idea slot, a font). Those are not failures of this mod.
"""
import pathlib
import re
import sys

MOD = pathlib.Path(__file__).resolve().parent / "chuiit"
GAME = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else r"C:\Program Files (x86)\Steam\steamapps\common\Hearts of Iron IV")
# shortcut: assumes Documents is in the home folder, pass the path if yours was moved (OneDrive)
MODS = pathlib.Path(sys.argv[2]) if len(sys.argv) > 2 else pathlib.Path.home() / "Documents/Paradox Interactive/Hearts of Iron IV/mod"
PREFIX = b"chuiit_"  # every name this mod defines starts with it

SCRIPTS = [
    "common/scripted_guis/chuiit_scripted_guis.txt",
    "common/scripted_effects/chuiit_scripted_effects.txt",
    "common/scripted_localisation/chuiit_scripted_localisation.txt",
    "common/dynamic_modifiers/chuiit_dynamic_modifiers.txt",
    "common/decisions/chuiit_decisions.txt",
    "common/decisions/categories/chuiit_decision_categories.txt",
]
# Words that are file structure or arguments, not effects or triggers, so the game's docs do not list them.
SYNTAX = set(
    "limit NOT var value min max modifier specialization name text trigger localization_key defined_text "
    "scripted_gui context_type window_name visible effects triggers ai_enabled icon cost fire_only_once "
    "complete_effect ai_will_do factor enable else".split()
)

errors, warnings = [], []
overlay = None  # (folder, replace_path list) of another mod while the checks are repeated with it loaded


def script(path):
    """A script file without its comments."""
    return re.sub(r"#.*", "", path.read_text(encoding="utf-8-sig", errors="replace"))


def game_file(rel):
    mine = overlay and overlay[0] / rel
    return mine if mine and mine.exists() else GAME / rel


def game_scripts(pattern):
    """Game files as they load: a mod's file replaces the vanilla file of that name, replace_path drops the vanilla folder."""
    files = {p.name: p for p in GAME.glob(pattern)}
    if overlay:
        if pattern.rsplit("/", 1)[0] in overlay[1]:
            files = {}
        files.update((p.name, p) for p in overlay[0].glob(pattern))
    return "\n".join(script(files[name]) for name in sorted(files))


def documented(kind):
    doc = (GAME / "documentation" / f"{kind}_documentation.md").read_text(encoding="utf-8", errors="replace")
    return set(re.findall(r"^## (\w+)$", doc, re.M))


def check_modifiers():
    """Every modifier must be one vanilla itself sets somewhere outside the MIO files."""
    mods = set(re.findall(r"^\t(\w+) = chuiit_\1$", script(MOD / SCRIPTS[3]), re.M))
    seen = set()
    for path in (GAME / "common").rglob("*.txt"):
        # MIO traits use modifiers that only work inside an organisation, so they prove nothing for a country
        if "military_industrial_organization" not in path.parts:
            seen.update(mods.intersection(re.findall(r"(\w+)\s*=", script(path))))
    for mod in sorted(mods - seen):
        errors.append(f"modifier never used by vanilla outside MIO files: {mod}")
    return mods


def check_script_words(mods):
    known = documented("effects") | documented("triggers") | SYNTAX | mods
    for rel in SCRIPTS:
        for word in sorted(set(re.findall(r"(\w+) =", script(MOD / rel)))):
            if not word.startswith("chuiit_") and word not in known:
                errors.append(f"{rel}: '{word}' is not a documented effect or trigger")


def check_assets(gui, everything):
    sprites = set(re.findall(r'name\s*=\s*"(GFX_\w+)"', game_scripts("interface/*.gfx")))
    wanted = set(re.findall(r'(?:quadTextureSprite|spriteType) = "(\w+)"', gui))
    wanted |= {"GFX_decision_" + icon for icon in re.findall(r"icon = (\w+)", script(MOD / SCRIPTS[4]))}
    wanted |= {"GFX_decision_category_" + icon for icon in re.findall(r"icon = (\w+)", script(MOD / SCRIPTS[5]))}
    for sprite in sorted(wanted - sprites):
        errors.append(f"sprite not in the game: {sprite}")
    specs = set(re.findall(r"^(specialization_\w+)\s*=", game_scripts("common/special_projects/specialization/*.txt"), re.M))
    for spec in sorted(set(re.findall(r"specialization = (\w+)", everything)) - specs):
        errors.append(f"special project specialization not in the game: {spec}")


def check_slots(undocumented):
    """<idea slot>_cost_factor exists only while the slot does, and total conversions rename slots."""
    slots = set(re.findall(r"slot\s*=\s*(\w+)", game_scripts("common/idea_tags/*.txt")))
    for mod in sorted(undocumented):
        if mod.removesuffix("_cost_factor") not in slots:
            errors.append(f"no idea slot behind {mod}, it will do nothing")


def check_shortcuts(gui):
    # A key name is real if a vanilla window uses it or the game executable holds it in its key-name table.
    used = set(re.findall(r'shortcut\s*=\s*"([^"]+)"', game_scripts("interface/*.gui"), re.I))
    exe = (GAME / "hoi4.exe").read_bytes() if (GAME / "hoi4.exe").exists() else b""
    for key in sorted(set(re.findall(r'shortcut = "([^"]+)"', gui)) - used):
        # vanilla uses "1" and "2"; the other digits follow the same pattern
        if not key.isdigit() and b"\0" + key.encode() + b"\0" not in exe:
            errors.append(f"shortcut key name is neither used by a vanilla window nor in hoi4.exe: {key}")


def fonts(wanted):
    """(font name, "l_korean" or None for the default) -> {character: width in pixels}"""
    table = {}
    for block in re.split(r"\bbitmapfont", game_scripts("interface/*.gfx"))[1:]:
        name = re.search(r'name\s*=\s*"(\w+)"', block)
        langs = re.search(r"languages\s*=\s*\{([^}]*)\}", block) if block.startswith("_override") else None
        if not name or name.group(1) not in wanted or (langs and "l_korean" not in langs.group(1)):
            continue
        glyphs = {}
        for path in re.findall(r'"(gfx/fonts/[^"]+)"', block):
            fnt = game_file(path + ".fnt")
            if fnt.exists():
                chars = re.findall(r"char id=(\d+) .*?xadvance=(-?\d+)", fnt.read_text(encoding="utf-8", errors="replace"))
                glyphs.update((chr(int(c)), int(w)) for c, w in chars)
        table[name.group(1), "l_korean" if langs else None] = glyphs
    return table


def check_texts(gui):
    """Every character must exist in the font used for that language, and fixed text must fit its box."""
    shown = set(re.findall(r'font = "(\w+)" text = "(\w+)".*?maxWidth = (\d+)', gui))
    shown |= {(font, label, "0") for font, label in re.findall(r'buttonFont = "(\w+)" buttonText = "([^"]+)"', gui)}
    table = fonts({font for font, _, _ in shown})
    for lang in ("english", "korean"):
        path = MOD / f"localisation/{lang}/chuiit_l_{lang}.yml"
        if not path.read_bytes().startswith(b"\xef\xbb\xbf"):
            errors.append(f"{path.name}: not UTF-8 with BOM, the game will not read it")
        loc = dict(re.findall(r'^ (\w+):0 "(.*)"$', path.read_text(encoding="utf-8-sig"), re.M))
        for font, key, width in sorted(shown):
            glyphs = table.get((font, f"l_{lang}")) or table.get((font, None))
            if not glyphs:
                errors.append(f"font not in the game ({lang}): {font}")
                continue
            raw = loc.get(key, key)  # digits and "<" ">" are written straight on the button
            for line in re.sub(r"\[[^\]]*\]|§.", "", raw).split("\\n"):
                missing = sorted(set(line) - set(glyphs))
                if missing:
                    errors.append(f"{lang} {key}: font {font} has no glyph for {' '.join(missing)}")
                # text with [script values] has no fixed width
                elif int(width) and "[" not in raw and sum(glyphs[c] for c in line) > int(width):
                    errors.append(f"{lang} {key}: '{line}' is {sum(glyphs[c] for c in line)}px, box is {width}px")
    return len(shown)


def check_installed_mods(gui, everything, undocumented):
    """Shared file paths and names are errors. What a mod removes from the game is a warning."""
    global overlay
    ours = [p.relative_to(MOD).as_posix() for p in MOD.rglob("*") if p.is_file() and p.name != "descriptor.mod"]
    count = 0
    for entry in sorted(MODS.glob("*.mod")):
        desc = entry.read_text(encoding="utf-8-sig", errors="replace")
        name, path = (re.search(rf'^{key}\s*=\s*"(.*)"', desc, re.M) for key in ("name", "path"))
        root = MODS.parent / path.group(1) if path else None  # an absolute path stays as it is
        if not root or not root.is_dir() or root.name == MOD.name:
            continue
        count += 1
        label = name.group(1) if name else entry.name
        for rel in ours:
            if (root / rel).exists():
                errors.append(f"{label}: has the same file, one would replace the other: {rel}")
        for folder in sorted({rel.rsplit("/", 1)[0] for rel in ours}):
            for file in (root / folder).glob("*.*"):
                if file.is_file() and PREFIX in file.read_bytes():
                    errors.append(f"{label}: also uses the name prefix {PREFIX.decode()} in {folder}/{file.name}")
        overlay = (root, re.findall(r'^replace_path\s*=\s*"(.*)"', desc, re.M))
        mark = len(errors)
        check_assets(gui, everything)
        check_texts(gui)
        check_slots(undocumented)
        overlay = None
        warnings.extend(f"with {label}: {line}" for line in errors[mark:])
        del errors[mark:]
    return count


def main():
    if not (GAME / "documentation").is_dir():
        sys.exit(f"game folder not found: {GAME}")
    if not MOD.is_dir():
        sys.exit("run gen.py first")
    gui = script(MOD / "interface/chuiit_value_tuner.gui")
    everything = gui + "".join(script(MOD / rel) for rel in SCRIPTS)
    mods = check_modifiers()
    check_script_words(mods)
    check_assets(gui, everything)
    check_shortcuts(gui)
    undocumented = mods - documented("modifiers")
    check_slots(undocumented)
    texts = check_texts(gui)
    others = check_installed_mods(gui, everything, undocumented)
    for line in warnings:
        print("warning:", line)
    for line in errors:
        print("ERROR:", line)
    print(f"checked {len(mods)} modifiers and {texts} texts in 2 languages, and against {others} installed mods: "
          f"{len(errors)} errors, {len(warnings)} warnings")
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
