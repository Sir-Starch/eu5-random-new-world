"""RNW Workshop page cards: the illustrated panels between the section banners.

A card is a small HTML page in the banners' Terra Incognita look, photographed at 1260 px (Steam
shows it at 630) by ``shoot.mjs``. Its words are in ``cards.toml``; the names of controls, world types
and map lenses come from the window's and the game's catalogues through ``website/sitegen.py``, so a
card always names a button as the player sees it.

Cards are ``w/<language code>-<card>-<revision>.jpg``. Steam caches a picture by its URL: raise the
card's revision in ``CARDS`` when its picture changes after publication, and update the texts.

    python docs/images/workshop/make_cards.py                       # every card, every language
    python docs/images/workshop/make_cards.py --only russian -o DIR # one language, elsewhere

The three compatibility cards show the other mods' own Workshop pictures, small, as labels of links
to those mods. The originals are not kept in the repository: ``MOD_ICONS`` names each one's address
and hash, and the script reads it from ``local_data/workshop-icons`` or fetches it there.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
import tempfile
import tomllib
import urllib.request
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(HERE), str(ROOT / "website")]

import make_banners as banners  # noqa: E402
import sitegen  # noqa: E402

IMAGES = ROOT / "docs" / "images"
SHOWCASE = IMAGES / "showcase"
GUIDE = ROOT / "website" / "public" / "assets"
THEME = ROOT / "desktop" / "src" / "assets" / "incognita"
ICON_STORE = ROOT / "local_data" / "workshop-icons"
W = 1260

# card id -> revision (in the file name; see the module's note on Steam's cache)
CARDS = {
    "types": 1, "continents": 1, "hidden": 1, "peoples": 1, "editor": 1, "lenses": 1, "steps": 1, "ready": 1,
    "rules": 1, "dawn": 1, "refined": 1, "goods": 1, "status": 1, "kofi": 1,
}  # fmt: skip

STEAM = "https://images.steamusercontent.com/ugc"
# The mods' own Workshop pictures, read 2026-12-27: address, SHA-256.
MOD_ICONS = {
    "1444": (
        f"{STEAM}/12409213961085396884/7A50414DAA5C19EA0843B862AC2F887E40022FF6/",
        "725eb6cf053a2774b8c897b393ebc45ec24f9af218db0ad8ad69d4ff858504f0",
    ),
    "refined": (
        f"{STEAM}/13385921932645191261/CE24594C013A434D4B3DB5C9D8D252C98FFA3930/",
        "d3c0e2ba8e175b31fad1204fdd45fd4ed800db7d647085cddfa2e8917e49d6c3",
    ),
    "goods": (
        f"{STEAM}/15787908738870867449/7DDA88EB9CD8866C90085EFE3CCC8E157774E288/",
        "4b95e737270fa3dc2b1b38ab191999f249d7e7b1c4846542bf3ebfa47bf68ccf",
    ),
    "coil": (
        f"{STEAM}/11482369782348173048/F6752181B22C7F86A5C8F1707434F140A4F51B76/",
        "e49fb14e87d43f3e9f8a0b95e1b91bf5007178c8ebdbc861d0378666d2bc3069",
    ),
}

WORLD_TYPES = (
    "supercontinent", "continents", "small_continents", "archipelago", "islands", "wall",
    "omerika", "fantasy",
)  # fmt: skip
# Where the continents' names stand on the picture of the whole world, in percent.
WORLD_NAMES = (("america", 14, 95), ("africa", 43, 94), ("oceania", 80, 94))
LENSES = ("land", "countries", "cultures", "resources", "development")
# The land editor's brushes, in its colours (docs/images/09-land-editor.png).
BRUSHES = (
    ("sea", "#223f66"), ("land", "#74a55f"), ("mountains", "#82604f"), ("highlands", "#d9aa4e"),
    ("lowlands", "#a9d18e"), ("lake", "#3f7fe0"), ("wasteland", "#94709c"),
)  # fmt: skip

GOLD, PAPER, INK = banners.GOLD, banners.PAPER, banners.INK
SERIF = {
    "japanese": "'Noto Serif CJK JP'",
    "korean": "'Noto Serif CJK KR'",
    "simp_chinese": "'Noto Serif CJK SC'",
}
SANS = {
    "japanese": "'Noto Sans CJK JP'",
    "korean": "'Noto Sans CJK KR'",
    "simp_chinese": "'Noto Sans CJK SC'",
}


def mod_icon(name: str) -> Path:
    url, digest = MOD_ICONS[name]
    path = ICON_STORE / name
    if not path.is_file():
        ICON_STORE.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(url, timeout=60) as answer:
            path.write_bytes(answer.read())
    if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
        msg = f"{path} is not the picture recorded in MOD_ICONS; look at it, then record it"
        raise SystemExit(msg)
    return path


def read_words() -> dict[str, dict[str, str]]:
    """The cards' own words; every language must have the English keys, terms and emphasis."""
    words: dict[str, dict[str, str]] = tomllib.loads(
        (HERE / "cards.toml").read_text(encoding="utf-8")
    )
    english = words["english"]
    problems = [f"{lang} is missing" for lang in banners.CODES.keys() - words.keys()]
    for lang, texts in words.items():
        problems += [f"{lang}: {key}" for key in english.keys() ^ texts.keys()]
        problems += [
            f"{lang}: {key} changes its terms"
            for key in english.keys() & texts.keys()
            if sitegen.markup_signature(english[key]) != sitegen.markup_signature(texts[key])
        ]
    if problems:
        raise SystemExit("cards.toml:\n  " + "\n  ".join(problems))
    return words


def prepare(out: Path) -> None:
    """Every picture the cards place, cropped once for all languages."""

    def crop(name: str, source: Path, box: tuple[int, int, int, int] | None, width: int) -> None:
        with Image.open(source) as im:
            part = im.convert("RGB").crop(box) if box else im.convert("RGB")
        height = round(part.height * width / part.width)
        part.resize((width, height), Image.Resampling.LANCZOS).save(out / f"{name}.png")

    for kind in (*WORLD_TYPES, "own"):
        crop(kind, HERE / "shots" / f"type-{kind}.jpg", None, 800)
    crop("world", HERE / "shots" / "world.jpg", None, W)
    for lens in LENSES:
        crop(f"lens-{lens}", HERE / "shots" / f"lens-{lens}.jpg", None, W)
    crop("covered", SHOWCASE / "02-lobby-terra-incognita.png", (0, 0, 2520, 1200), 900)
    crop("shown", SHOWCASE / "05-native-realms.png", (520, 60, 2560, 1031), 900)
    crop("country", SHOWCASE / "04-playable-native-societies.png", (0, 0, 742, 860), 742)
    crop("realms", SHOWCASE / "04-playable-native-societies.png", (720, 590, 1980, 1050), 900)
    crop("chronicle", SHOWCASE / "history-simulation.png", (960, 630, 1995, 1030), 1035)
    crop("editor-land", IMAGES / "09-land-editor.png", (0, 80, 1198, 790), 1220)
    crop("editor-edit", IMAGES / "10-edit-tab.png", (903, 336, 1271, 610), 740)
    for name in MOD_ICONS:
        crop(name, mod_icon(name), None, 400)
    pour(HERE / "shots" / "type-fantasy.jpg", out / "coffee.png")


def pour(source: Path, target: Path) -> None:
    """The mod's cover world as latte art: its land in milk foam, its sea in coffee."""
    with Image.open(source) as im:
        world = (
            im.convert("RGB").crop((125, 60, 805, 740)).resize((720, 720), Image.Resampling.LANCZOS)
        )
    rgb = np.asarray(world).astype(np.float32)
    red, green, blue = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    old_world = np.ptp(rgb, axis=2) < 16  # grey: Greenland and its neighbours
    land = ((np.maximum(red, green) > blue * 0.98) | (rgb.min(axis=2) > 150)) & ~(
        old_world & (rgb.max(axis=2) < 135)
    )

    def soft(mask: np.ndarray, radius: float) -> np.ndarray:
        picture = Image.fromarray((mask * 255).astype(np.uint8))
        return np.asarray(picture.filter(ImageFilter.GaussianBlur(radius))).astype(np.float32) / 255

    foam = np.clip((soft(land, 3.2) - 0.32) / 0.3, 0, 1)[..., None]
    halo = soft(land, 16)[..., None]
    y, x = np.mgrid[-1:1:720j, -1:1:720j]
    edge = np.clip(np.hypot(x, y), 0, 1)[..., None] ** 5
    coffee = np.array((92, 50, 24)) + halo * np.array((66, 42, 22)) + edge * np.array((62, 38, 16))
    milk = np.array((250, 232, 200)) - (1 - soft(land, 7)[..., None]) * np.array((44, 62, 78))
    shade = (soft(land, 4) - np.roll(soft(land, 4), (5, 5), (0, 1)))[..., None] * 34
    cup = coffee * (1 - foam) + (milk + shade) * foam
    Image.fromarray(np.clip(cup, 0, 255).astype(np.uint8)).save(target)


STYLE = """
* { box-sizing: border-box; margin: 0; }
html { background: transparent; }
#card { width: 1260px; position: relative; color: GOLD; font: 27px/1.36 SANS, 'Noto Sans', sans-serif;
  background: linear-gradient(105deg, rgb(98 86 76 / 60%), rgb(56 48 42 / 60%)), url(THEME/panel.jpg);
  border: 2px solid #8f7b57; outline: 2px solid rgb(233 217 180 / 32%); outline-offset: -12px; padding: 24px; }
h3, .cap { font-family: Cinzel, SERIF, 'Noto Serif', serif; font-weight: 700; line-height: 1.2; }
:lang(ko) { word-break: keep-all; }
:lang(ja) { word-break: auto-phrase; }
h3:lang(tr), .cap:lang(tr) { text-transform: uppercase; font-size: 26px !important; }
h3 { font-size: 34px; letter-spacing: .5px; text-wrap: balance; }
p { color: #ddd0b3; text-wrap: pretty; }
.ui, .gm, strong { color: #fff3d2; font-weight: 700; }
.pic { position: relative; overflow: hidden; border: 2px solid #b29a6b; background: #172d5b; }
.pic img { display: block; width: 100%; height: 100%; object-fit: cover; }
.cap { position: absolute; left: 0; right: 0; bottom: 0; padding: 9px 12px 11px; text-align: center; font-size: 29px;
  color: INK; background: linear-gradient(#e6d6b2, #cbb68f); border-top: 2px solid #6d5a40; text-wrap: balance; }
.grid { display: grid; gap: 16px; }
.svg { flex: none; fill: none; stroke: currentColor; stroke-width: 1.7; stroke-linecap: round; stroke-linejoin: round; }
.tile { background: rgb(24 19 15 / 58%); border: 1.5px solid rgb(178 154 107 / 60%); padding: 20px 22px; }
.num { display: inline-grid; place-items: center; width: 62px; height: 62px; flex: none; border-radius: 50%; color: INK;
  background: PAPER; border: 3px double #6d5a40; font: 700 36px/1 Cinzel, 'Noto Serif', serif; }
.row { display: flex; align-items: center; gap: 18px; }
"""


def svg(name: str, size: int, color: str = GOLD) -> str:
    return (
        f'<svg class="svg" style="color:{color}" width="{size}" height="{size}" viewBox="0 0 24 24">'
        f"{SHAPES.get(name) or sitegen.ICONS[name]}</svg>"
    )


SHAPES = {
    "layers": '<path d="m12 3 9 5-9 5-9-5z"/><path d="m3 12.5 9 5 9-5"/><path d="m3 17 9 5 9-5"/>',
    "peaks": '<path d="m2.5 19 6.5-12 4 7 2.5-4 6 9z"/><path d="m7 11 2 1.6 2-1.6"/>',
    "spark": '<path d="M12 3v6M12 15v6M3 12h6M15 12h6M6 6l3 3M15 15l3 3M18 6l-3 3M9 15l-3 3"/>',
    "picture": '<rect x="3" y="4.5" width="18" height="15" rx="1.5"/><path d="m4 17 5-6 4 4.5 2.5-2.5L20 17"/><circle cx="15.5" cy="9" r="1.5"/>',
    "quill": '<path d="M20 4C11 5 6.5 10 5 19"/><path d="M20 4c0 7-4.5 11-12 11.5"/><path d="M4 21h9"/>',
    "disk": '<path d="M5 4h11l3 3v13H5z"/><path d="M8.5 4v5h6V4M8 20v-6h8v6"/>',
    "chip": '<rect x="5.5" y="5.5" width="13" height="13" rx="1.5"/><path d="M9.5 2.500v3M14.5 2.500v3M9.5 18.500v3M14.5 18.500v3M2.5 9.500h3M2.5 14.500h3M18.5 9.500h3M18.5 14.500h3"/>',
    "arrow": '<path d="M3 12h17M14 6l6 6-6 6"/>',
    "eye": '<path d="M2.5 12S6 5.5 12 5.5 21.5 12 21.5 12 18 18.5 12 18.5 2.5 12 2.5 12z"/><circle cx="12" cy="12" r="3"/><path d="M4 20 20 4"/>',
    "chevron": '<path d="m8 4 8 8-8 8"/>',
}


class Deck:
    """The cards of one language."""

    def __init__(self, page: sitegen.Page, words: dict[str, str]) -> None:
        self.page = page
        self.words = words
        self.lang = page.language.game

    def t(self, key: str) -> str:
        return self.page.inline(self.words[key])

    def ui(self, key: str) -> str:
        return sitegen.esc(self.page.ui(key))

    @staticmethod
    def pic(name: str, caption: str, style: str, *, img: str = "") -> str:
        cap = f'<div class="cap">{caption}</div>' if caption else ""
        return f'<div class="pic" style="{style}"><img src="{name}.png" style="{img}">{cap}</div>'

    def types(self) -> str:
        """Every type as the window draws it, and a land painted in its editor."""
        names = {kind: self.ui(f"type.{kind}") for kind in WORLD_TYPES} | {"own": self.t("own")}
        tiles = [
            self.pic(kind, name, "height:440px", img="height:385px") for kind, name in names.items()
        ]
        return (
            f'<div class="grid" style="grid-template-columns:repeat(3,1fr)">{"".join(tiles)}</div>'
        )

    def continents(self) -> str:
        """One world with all three continents made anew, and what the player may choose."""
        notes = "".join(
            f'<div class="tile row" style="padding:16px 20px;gap:18px">{svg(icon, 44)}<p>{self.t(key)}</p></div>'
            for icon, key in (("globe", "more_any"), ("layers", "more_each"), ("flag", "more_keep"))
        )
        names = "".join(
            f'<b class="cap" style="right:auto;bottom:auto;left:{x}%;top:{y}%;transform:translate(-50%,-50%);padding:6px 18px;border:2px solid #6d5a40;font-size:27px">{self.ui(f"continent.{name}")}</b>'
            for name, x, y in WORLD_NAMES
        )
        return (
            f'<h3 style="text-align:center;margin-bottom:18px">{self.t("more")}</h3>'
            f'<div class="pic" style="height:602px"><img src="world.png">{names}</div>'
            f'<div class="grid" style="grid-template-columns:repeat(3,1fr);margin-top:16px">{notes}</div>'
        )

    def hidden(self) -> str:
        return (
            f'<div class="row" style="justify-content:center;margin-bottom:18px">{svg("eye", 44)}'
            f"<h3>{self.t('hidden_title')}</h3></div>"
            '<div class="grid" style="grid-template-columns:1fr 1fr">'
            f"{self.pic('covered', self.t('hidden'), 'height:340px', img='height:auto')}"
            f"{self.pic('shown', self.t('shown'), 'height:340px', img='height:auto')}</div>"
        )

    def peoples(self) -> str:
        return (
            '<div class="grid" style="grid-template-columns:480px 1fr;grid-template-rows:300px 330px">'
            f"{self.pic('country', self.t('lead'), 'grid-row:1/3', img='object-position:top left')}"
            f"{self.pic('realms', self.t('peoples'), '')}"
            f"{self.pic('chronicle', self.t('past'), '', img='height:auto')}</div>"
        )

    def editor(self) -> str:
        brushes = "".join(
            f'<span class="row" style="gap:10px"><i style="width:30px;height:30px;background:{color};'
            f'border:2px solid {GOLD}"></i>{self.ui(f"editor.kind.{kind}")}</span>'
            for kind, color in BRUSHES
        )
        points = "".join(
            f'<div class="row">{svg(icon, 46)}<h3 style="font-size:28px">{text}</h3></div>'
            for icon, text in (
                ("layers", self.t("layers")),
                ("peaks", self.t("terrain")),
                ("spark", self.t("fantasy")),
                ("picture", self.t("picture")),
                ("quill", self.t("names")),
            )
        )
        return (
            f"{self.pic('editor-land', self.t('paint'), 'height:640px', img='height:auto')}"
            '<div class="tile" style="display:flex;flex-wrap:wrap;justify-content:center;gap:10px 28px;'
            f'margin:16px 0;padding:14px 10px;color:#fff3d2">{brushes}</div>'
            '<div class="grid" style="grid-template-columns:640px 1fr">'
            f"{self.pic('editor-edit', self.t('finished'), 'height:500px', img='height:auto')}"
            f'<div class="tile" style="display:flex;flex-direction:column;justify-content:space-between">{points}</div></div>'
        )

    def lenses(self) -> str:
        """One world, five lenses: slanted strips of the same view."""
        height, lean, n = 590, 70, len(LENSES)
        inner = W - 56  # the card's padding and border, and the picture's
        step = (inner + lean) / n
        strips, rules, names = [], [], []
        for i, lens in enumerate(LENSES):
            left, right = i * step, (i + 1) * step
            points = (
                (left, 0), (right, 0), (right - lean, height), (left - lean, height)
            )  # fmt: skip
            shape = ",".join(f"{x:.0f}px {y}px" for x, y in points)
            strips.append(f'<img src="lens-{lens}.png" style="clip-path:polygon({shape})">')
            if i:
                rules.append(f'<path d="M{left:.0f} 0 {left - lean:.0f} {height}"/>')
            names.append(self.ui(f"layer.{lens}"))
        size = 25 if max(map(len, names)) < 15 else 23  # a fifth of the card for each name
        return (
            "<style>.lens img{position:absolute;inset:0;width:100%;height:100%;object-fit:cover}"
            ".names{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));position:static}</style>"
            f'<div class="pic lens" style="height:{height}px">{"".join(strips)}'
            f'<svg style="position:absolute;inset:0" width="{inner}" height="{height}" stroke="{GOLD}" stroke-width="5">{"".join(rules)}</svg></div>'
            f'<div class="cap names" style="font-size:{size}px;padding:12px 0">{"".join(f"<span>{name}</span>" for name in names)}</div>'
        )

    def steps(self) -> str:
        slug = self.page.language.slug
        folder = (
            f'<div style="height:100%;padding:0 22px;display:flex;flex-direction:column;justify-content:center"><img src="{(GUIDE / "step1.webp").as_uri()}" style="width:100%;height:auto">'
            f'<div class="row" style="justify-content:center;margin:16px 0;transform:rotate(90deg)">{svg("arrow", 40)}</div>'
            '<div class="row" style="gap:14px;background:#f4f1ea;color:#1c1c1c;padding:14px 16px;font-size:25px;white-space:nowrap">'
            '<img src="app.png" style="width:44px;height:44px">Random New World Generator.exe</div></div>'
        )
        pictures = [folder] + [
            f'<img src="{(GUIDE / name).as_uri()}" style="object-fit:contain">'
            for name in (f"step2-{slug}.webp", f"step3-{slug}.webp", "step4.webp")
        ]
        tiles = "".join(
            f'<div class="tile" style="padding:18px"><div class="row" style="min-height:82px;margin-bottom:12px"><span class="num">{i}</span>'
            f"<h3 style='font-size:31px'>{self.t(f'step{i}')}</h3></div>"
            f'<div class="pic" style="height:380px;background:#1f2126">{picture}</div>'
            f'<p style="margin-top:14px">{self.t(f"step{i}_text")}</p></div>'
            for i, picture in enumerate(pictures, 1)
        )
        return f'<div class="grid" style="grid-template-columns:1fr 1fr">{tiles}</div>'

    def ready(self) -> str:
        return (
            '<div class="row" style="gap:28px">'
            f"{self.pic('coil', '', 'width:330px;height:230px;flex:none')}"
            f'<div style="flex:1"><h3 style="margin-bottom:10px">{self.t("ready")}</h3><p>{self.t("ready_text")}</p></div>'
            f"{svg('chevron', 52)}</div>"
        )

    def rules(self) -> str:
        ram = (
            f'<div class="tile row" style="grid-column:1/3;gap:26px">{svg("chip", 92)}'
            f'<div><h3 style="margin-bottom:6px">{self.t("ram")}</h3><p>{self.t("ram_text")}</p></div></div>'
        )
        tiles = "".join(
            f'<div class="tile"><div class="row" style="margin-bottom:10px">{svg(icon, 54)}<h3 style="font-size:30px">{self.t(f"rule{i}")}</h3></div>'
            f"<p>{self.t(f'rule{i}_text')}</p></div>"
            for i, icon in enumerate(("flag", "globe", "restart", "disk"), 1)
        )
        return f'<div class="grid" style="grid-template-columns:1fr 1fr">{ram}{tiles}</div>'

    def _mod(self, icon: str, name: str, *, first: bool) -> str:
        """A row that is a link: the mod's own picture and name, the verdict, the load order."""

        def chip(number: int, text: str) -> str:
            return (
                '<span class="row" style="gap:10px;background:rgb(24 19 15 / 60%);border:1.5px solid #b29a6b;padding:5px 16px 5px 6px">'
                f'<span class="num" style="width:38px;height:38px;font-size:23px;border-width:2px">{number}</span>{text}</span>'
            )

        order = (
            f'<div class="row" style="gap:12px;margin-top:14px;font-size:25px;color:#fff3d2;flex-wrap:wrap"><span style="color:#ddd0b3">{self.t("order")}</span>'
            f"{chip(1, name.split(' — ', maxsplit=1)[0])}{svg('arrow', 30)}{chip(2, self.t('world_mod'))}</div>"
            if first
            else ""
        )
        return (
            '<div class="row" style="gap:26px">'
            f'<div class="pic" style="width:150px;height:150px;flex:none"><img src="{icon}.png"></div>'
            f'<div style="flex:1"><div class="row" style="justify-content:space-between"><h3 lang="en" style="font-size:36px">{name}</h3>'
            '<span class="row" style="gap:8px;color:#a9dd8c;font-weight:700;font-size:28px;white-space:nowrap">'
            f"{svg('ok', 40, '#a9dd8c')}{self.t('compatible')}</span></div>{order}</div>{svg('chevron', 44)}</div>"
        )

    def dawn(self) -> str:
        return self._mod("1444", "1444 — The Dawn of Discovery", first=True)

    def refined(self) -> str:
        return self._mod("refined", "Refined Colonization", first=True)

    def goods(self) -> str:
        return self._mod("goods", "Just Goods", first=False)

    def status(self) -> str:
        rows = "".join(
            f'<div class="row" style="padding:15px 20px;{"" if i % 2 else "background:rgb(24 19 15 / 52%)"}">'
            f"{svg(mark, 52, color)}"
            f'<h3{" lang=en" if key == "pillars" else ""} style="font-size:27px;width:376px;flex:none;hyphens:auto">{"Across the Pillars" if key == "pillars" else self.t(key)}</h3>'
            f'<p style="font-size:26px">{self.t(f"{key}_text")}</p></div>'
            for i, (key, mark, color) in enumerate(
                (
                    ("pillars", "ok", "#a9dd8c"),
                    ("multiplayer", "ok", "#a9dd8c"),
                    ("ironman", "ok", "#a9dd8c"),
                    ("system", "ok", "#a9dd8c"),
                    ("maps", "no", "#f08a72"),
                )
            )
        )
        return f'<div style="border:1.5px solid rgb(178 154 107 / 60%)">{rows}</div>'

    def kofi(self) -> str:
        """The ask, the Ko-fi button and a cup whose foam is the mod's cover world."""
        size = 60 if self.lang not in SERIF else 56
        mark = f'<svg width="50" height="50" viewBox="-12 -12 24 24">{banners.brand(banners.KOFI_PATH, "#fff", 24)}</svg>'
        return (
            "<style>#card{height:420px;overflow:hidden;padding:0}"
            ".light{position:absolute;inset:0;background:radial-gradient(circle at 985px 210px,rgb(255 205 130 / 34%),transparent 560px)}"
            ".cup,.cup *{position:absolute;border-radius:50%}"
            ".saucer{left:735px;top:-45px;width:510px;height:510px;background:radial-gradient(circle at 42% 36%,#fbf1da,#e0cda4 62%,#b99f72);"
            "box-shadow:0 26px 50px rgb(0 0 0 / 60%),inset 0 0 0 9px #a63f36,inset 0 0 0 13px #f2e3c0,inset 0 0 0 15px #a63f36}"
            ".handle{left:1080px;top:27px;width:124px;height:62px;border-radius:31px!important;transform:rotate(-45deg);background:linear-gradient(#fff8e6,#cdb684);box-shadow:0 12px 18px rgb(60 35 15 / 50%)}"
            ".body{left:800px;top:20px;width:380px;height:380px;background:radial-gradient(circle at 40% 34%,#fffaf0,#eaddbd 70%,#c9b386);box-shadow:10px 22px 34px rgb(60 35 15 / 55%)}"
            ".brew{left:818px;top:38px;width:344px;height:344px;overflow:hidden;box-shadow:0 0 0 3px #b89f70}"
            ".brew img{inset:0;width:100%;height:100%}.brew i{inset:0;box-shadow:inset 9px 14px 26px rgb(40 18 6 / 75%),inset -5px -6px 14px rgb(255 220 160 / 22%)}"
            ".ask{position:absolute;left:62px;top:0;bottom:0;width:640px;display:flex;flex-direction:column;justify-content:center;align-items:flex-start}"
            ".go{display:inline-flex;align-items:center;gap:16px;margin-top:26px;padding:11px 32px 11px 24px;border-radius:40px;background:#ff5e5b;color:#fff;"
            "font:700 33px/1 'Noto Sans',sans-serif;box-shadow:0 8px 20px rgb(0 0 0 / 45%),inset 0 2px 0 rgb(255 255 255 / 30%)}</style>"
            '<div class="light"></div><div class="cup"><div class="saucer"></div><div class="handle"></div><div class="body"></div>'
            '<div class="brew"><img src="coffee.png"><i></i></div></div>'
            f'<div class="ask"><p style="font-size:30px;color:#e2c99a">{self.t("coffee_ask")}</p>'
            f'<h3 style="font-size:{size}px!important;line-height:1.1;margin:8px 0 14px;color:#fff3d2">{self.t("coffee")}</h3>'
            f'<p style="font-size:28px;text-wrap:balance">{self.t("coffee_note")}</p>'
            f'<span class="go">{mark}ko-fi.com/rnw</span></div>'
        )

    def html(self, card: str) -> str:
        style = STYLE
        for name, value in {
            "GOLD": GOLD,
            "PAPER": PAPER,
            "INK": INK,
            "THEME": THEME.as_uri(),
            "SERIF": SERIF.get(self.lang, "'Noto Serif'"),
            "SANS": SANS.get(self.lang, "'Noto Sans'"),
        }.items():
            style = style.replace(name, value)
        body = getattr(self, card)()
        return (
            f'<!doctype html><html lang="{self.page.language.tag}"><meta charset="utf-8">'
            f'<style>{style}</style><div id="card">{body}</div></html>'
        )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("-o", "--out", type=Path, default=ROOT / "w")
    parser.add_argument(
        "--only", nargs="*", default=list(banners.CODES), choices=list(banners.CODES)
    )
    parser.add_argument("--cards", nargs="*", default=list(CARDS), choices=list(CARDS))
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    words = read_words()
    pages = {page.language.game: page for page, _ in sitegen.pages(frozenset(args.only))}
    with tempfile.TemporaryDirectory(prefix="rnw-cards-") as name:
        work = Path(name)
        prepare(work)
        with Image.open(ROOT / "packaging" / "assets" / "rnw-avatar.png") as im:
            im.convert("RGB").resize((88, 88), Image.Resampling.LANCZOS).save(work / "app.png")
        jobs = []
        for lang in args.only:
            deck, code = Deck(pages[lang], words[lang]), banners.CODES[lang]
            for card in args.cards:
                stem = f"{code}-{card}-{CARDS[card]}"
                (work / f"{stem}.html").write_text(deck.html(card), encoding="utf-8")
                jobs.append({"html": str(work / f"{stem}.html"), "png": str(work / f"{stem}.png")})
        (work / "jobs.json").write_text(json.dumps(jobs), encoding="utf-8")
        subprocess.run(["node", str(HERE / "shoot.mjs"), str(work / "jobs.json")], check=True)
        for job in jobs:
            png = Path(job["png"])
            with Image.open(png) as im:
                im.convert("RGB").save(
                    args.out / f"{png.stem}.jpg", quality=84, optimize=True, progressive=True
                )


if __name__ == "__main__":
    main()
