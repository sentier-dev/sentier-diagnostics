"""The frame a page of its own wears: the style sheet every Sentier site shares and its font,
copies taken from sentier-bafu (site/shared.json), shipped with the package as they are,
and light only. The page's own sheet holds its layout and no colour."""

from __future__ import annotations

import ast
import hashlib
import importlib.util
import json
import re
import tempfile
import unittest
from html.parser import HTMLParser
from importlib import resources
from pathlib import Path

from sentier_diagnostics import example, page

ROOT = Path(__file__).resolve().parent.parent
SHARED = ROOT / "site" / "shared.json"
#: The properties that carry a colour. The page's own sheet sets none of them.
COLOUR = re.compile(
    r"(?:color|background(?:-color|-image)?|border(?:-(?:top|right|bottom|left|block|inline)"
    r"(?:-(?:start|end))?)?(?:-color)?|outline(?:-color)?|fill|stroke|box-shadow|text-shadow|"
    r"accent-color|caret-color|text-decoration(?:-color)?|column-rule(?:-color)?|scrollbar-color)"
)


def bare(css: str) -> str:
    return re.sub(r"/\*.*?\*/", "", css, flags=re.DOTALL)


def dark_settings(css: str) -> list[str]:
    """What in a style sheet follows a dark setting: any query on the reader's colour scheme,
    `light-dark()`, and a `color-scheme` that is not `light` alone. Comments aside."""
    text = bare(css)
    found = [m.group(0) for m in re.finditer(r"prefers-color-scheme[^){]*", text)]
    found += [m.group(0) for m in re.finditer(r"light-dark\(", text)]
    found += [
        m.group(0)
        for m in re.finditer(r"(?<![\w-])color-scheme\s*:\s*([^;}]*)", text)
        if m.group(1).strip() != "light"
    ]
    return found


def declarations(css: str) -> list[tuple[str, str]]:
    """(property, value) of every declaration of a sheet with no nested blocks."""
    found = []
    for block in re.findall(r"\{([^{}]*)\}", bare(css)):
        for part in block.split(";"):
            if ":" in part:
                name, value = part.split(":", 1)
                found.append((name.strip().lower(), value.strip()))
    return found


def package_styles() -> dict[str, str]:
    """Every style the package ships: its sheets, the frame's sheet, and any <style> element
    or style attribute of its pages."""
    styles = {}
    folder = resources.files("sentier_diagnostics") / "page"
    for one in folder.iterdir():
        if one.name.endswith(".css"):
            styles[one.name] = one.read_text(encoding="utf-8")
        elif one.name.endswith(".html"):
            text = one.read_text(encoding="utf-8")
            for at, style in enumerate(
                re.findall(r"<style\b[^>]*>(.*?)</style>", text, re.DOTALL | re.IGNORECASE)
            ):
                styles[f"{one.name} <style> {at}"] = style
            for at, style in enumerate(
                re.findall(r"\bstyle\s*=\s*(\"[^\"]*\"|'[^']*')", text, re.IGNORECASE)
            ):
                styles[f"{one.name} style= {at}"] = "x {" + style[1:-1] + "}"
    for name, path in page.frame().items():
        if name.endswith(".css"):
            styles[f"frame/{name}"] = path.read_text(encoding="utf-8")
    return styles


def check_frame():
    """scripts/check_frame.py, the check of the frame every Sentier site runs (a shared copy)."""
    spec = importlib.util.spec_from_file_location("sentier_check_frame", ROOT / "scripts" / "check_frame.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class Tags(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tags = []

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))


def tags_of(text: str) -> list[tuple[str, dict]]:
    parser = Tags()
    parser.feed(text)
    return parser.tags


class Shipped(unittest.TestCase):
    def test_the_frame_the_package_holds_is_the_shared_copy(self):
        """In a checkout, the copies in site/; installed, the package's own: either way the
        bytes that site/shared.json records, so that no edited copy is shipped."""
        recorded = json.loads(SHARED.read_text(encoding="utf-8"))["files"]
        files = page.frame()
        self.assertEqual(tuple(files), page.FRAME)
        for name, path in files.items():
            with self.subTest(name, read=str(path)):
                self.assertIn(
                    f"site/{name}", recorded, "a file of the frame that was not taken from the source"
                )
                self.assertEqual(
                    hashlib.sha256(path.read_bytes()).hexdigest(),
                    recorded[f"site/{name}"],
                    f"{path} is not the file site/shared.json records",
                )

    def test_the_build_ships_the_files_the_page_writes(self):
        tree = ast.parse((ROOT / "setup.py").read_text(encoding="utf-8"))
        named = [
            ast.literal_eval(node.value)
            for node in tree.body
            if isinstance(node, ast.Assign) and any(getattr(t, "id", None) == "FRAME" for t in node.targets)
        ]
        self.assertEqual(named, [page.FRAME])
        manifest = (ROOT / "MANIFEST.in").read_text(encoding="utf-8").split()
        for name in page.FRAME:
            with self.subTest(name):
                self.assertIn(f"site/{name}", manifest)

    def test_the_frame_has_one_copy_here(self):
        # the build makes page/frame/ in the package from site/; a copy of it in the source
        # would be a second copy, and an editable one
        self.assertFalse((ROOT / "src" / "sentier_diagnostics" / "page" / "frame").exists())


class LightOnly(unittest.TestCase):
    def test_the_check_tells_a_dark_setting_from_none(self):
        for dark in (
            "@media (prefers-color-scheme: dark) { :root { --ink: #fff } }",
            "@media not (prefers-color-scheme: light) { a { color: red } }",
            ":root { color-scheme: light dark; }",
            ":root{color-scheme:dark}",
            "a { color: light-dark(#000, #fff) }",
        ):
            with self.subTest(dark):
                self.assertNotEqual(dark_settings(dark), [])
        for light in (
            ":root { color-scheme: light; }",
            "/* @media (prefers-color-scheme: dark) */ a { color: red }",
            # the component's colours for a dark host page follow the host's tokens, which
            # its script reads; no setting of the reader's
            '.sentier-diagnostics[data-sd-scheme="dark"] { --sd-ink: var(--ink, #e6eaee); }',
        ):
            with self.subTest(light):
                self.assertEqual(dark_settings(light), [])

    def test_no_style_of_the_package_follows_a_dark_setting(self):
        styles = package_styles()
        self.assertLessEqual({"diagnostics.css", "standalone.css", "frame/style.css"}, set(styles))
        for name, css in styles.items():
            with self.subTest(name):
                self.assertEqual(dark_settings(css), [])
                self.assertEqual(check_frame().check_dark(name, css), [])

    def test_the_script_writes_no_style(self):
        script = page.assets()["diagnostics.js"].read_text(encoding="utf-8")
        for said in ("colorScheme", "'color-scheme', ", "createElement('style')", "insertRule", "adoptedStyleSheets",
                     "CSSStyleSheet"):  # fmt: skip
            with self.subTest(said):
                self.assertNotIn(said, script)

    def test_the_page_of_its_own_says_it_is_light_only(self):
        text = page.assets(standalone=True)["index.html"].read_text(encoding="utf-8")
        meta = [a for t, a in tags_of(text) if t == "meta" and a.get("name") == "color-scheme"]
        self.assertEqual(meta, [{"name": "color-scheme", "content": "light"}])
        self.assertRegex(
            bare(page.frame()["style.css"].read_text(encoding="utf-8")),
            r":root\s*\{[^}]*color-scheme:\s*light;",
        )


class Written(unittest.TestCase):
    def test_the_page_wears_the_frame_and_loads_its_own_sheets_after_it(self):
        with tempfile.TemporaryDirectory() as folder:
            where = page.write(example.build(), Path(folder))
            for name, path in page.frame().items():
                with self.subTest(name):
                    self.assertEqual((where.parent / name).read_bytes(), path.read_bytes())
            tags = tags_of(where.read_text(encoding="utf-8"))
            sheets = [a["href"] for t, a in tags if t == "link" and a.get("rel") == "stylesheet"]
            self.assertEqual(sheets, ["style.css", "standalone.css", "diagnostics.css"])

    def test_the_body_lies_in_a_card_of_the_frame(self):
        """The body's ground is the frame's `--surface` and the page's is its paper: without a
        card the text ends where the ground does."""
        with tempfile.TemporaryDirectory() as folder:
            tags = tags_of(page.write(example.build(), Path(folder)).read_text(encoding="utf-8"))
        shown = [(tag, attrs.get("class")) for tag, attrs in tags]
        at = shown.index(("div", "sentier-diagnostics"))
        self.assertEqual(shown[at - 2 : at], [("h1", None), ("div", "card")])
        self.assertRegex(bare(page.frame()["style.css"].read_text(encoding="utf-8")), r"\.card \{[^}]*padding:")

    def test_the_frame_styles_no_class_of_the_body(self):
        """A class the body shares with the frame takes the frame's rule: `aside` once gave the
        legend and the bars of the distributions the margin of a site's side note."""
        folder = page.assets(standalone=True)
        own = set(re.findall(r"\.([a-zA-Z][\w-]*)", bare(folder["diagnostics.css"].read_text(encoding="utf-8"))))
        for said in re.findall(r'class="([^"]*)"', folder["body.html"].read_text(encoding="utf-8")):
            own.update(said.split())
        for said in re.findall(r"cls: ?([^,}]+)", folder["diagnostics.js"].read_text(encoding="utf-8")):
            own.update(name for text in re.findall(r"(?<!== )'([^']*)'", said) for name in text.split())
        self.assertIn("sd-bin-aside", own)
        self.assertIn("sd-legend", own)
        framed = set(re.findall(r"\.([a-zA-Z][\w-]*)", bare(page.frame()["style.css"].read_text(encoding="utf-8"))))
        self.assertIn("card", framed)
        self.assertEqual(own & framed, set())

    def test_a_menu_of_the_body_keeps_its_arrow_in_the_frame(self):
        """The frame takes the native arrow of a menu away and draws one; the body's ground
        covers that one, so the body gives the native one back."""
        self.assertRegex(bare(page.frame()["style.css"].read_text(encoding="utf-8")), r"select \{[^}]*appearance: none")
        css = bare(page.assets()["diagnostics.css"].read_text(encoding="utf-8"))
        menus = "".join(re.findall(r"\) select\s*\{([^{}]*)\}", css))
        self.assertRegex(menus, r"(?<!-)appearance: auto")

    def test_the_frame_loads_nothing_from_elsewhere(self):
        with tempfile.TemporaryDirectory() as folder:
            where = page.write(example.build(), Path(folder))
            css = bare((where.parent / "style.css").read_text(encoding="utf-8"))
            self.assertNotIn("@import", css)
            found = re.findall(r"url\(\s*(?:\"([^\"]*)\"|'([^']*)'|([^)'\"\s]*))\s*\)", css)
            addresses = [next(a for a in one if a) for one in found]
            self.assertGreater(len(addresses), 5)
            for address in addresses:
                if address.startswith("data:"):
                    continue
                with self.subTest(address):
                    self.assertNotRegex(address, r"^[a-z]+:|^//|^/|\.\.")
                    self.assertTrue((where.parent / address).is_file(), f"{address} is not beside the page")

    def test_the_layout_of_a_page_of_its_own_sets_no_colour(self):
        own = page.assets(standalone=True)["standalone.css"].read_text(encoding="utf-8")
        text = bare(own)
        self.assertIsNone(re.search(r"#[0-9a-fA-F]{3,8}\b", text))
        self.assertIsNone(re.search(r"\b(?:rgba?|hsla?|hwb|lab|lch|oklab|oklch|color|color-mix)\(", text))
        found = declarations(own)
        self.assertGreater(len(found), 3)
        for name, value in found:
            with self.subTest(name=name, value=value):
                self.assertFalse(name.startswith("--"), "a token of its own: the frame sets the tokens")
                self.assertIsNone(COLOUR.fullmatch(name), "a colour of its own: the frame sets the colours")
        self.assertEqual(check_frame().check_own("standalone.css", own), [])


if __name__ == "__main__":
    unittest.main()
