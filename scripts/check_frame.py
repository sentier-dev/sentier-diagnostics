"""The frame every Sentier site shares, checked on a built site.

    python3 scripts/check_frame.py SITE [--config site/config.json] [--shared site/style.css]

Every Sentier site is built from one frame, whose source is sentier-bafu: the index colour
of the site with its band over the masthead, a masthead in one row with the logo at 120 px,
the three signals, the run stage with a darker terminal, the footer, and light pages only.
The reasons are in sentier-bafu, site/README.md, "Why the frame is as it is" (WHY below).
This check reads what a reader receives, the built pages and their style sheets, and fails
when the frame is gone, whichever way it went: an edit of the shared style sheet, a rule
in a site's own style sheet, a page that leaves the frame out.

What it holds:

- The shared style sheet (`--shared`, found in SITE by its content) carries the frame's
  rules: the band, the masthead in one row from 68rem up, the logo at 7.5rem everywhere,
  a green tint for "good", and `color-scheme: light`.
- No other style sheet of the site and no `<style>` of a page sets a rule for the frame's
  classes (masthead, logo, site name, navigation, repository link, footer, index band), at
  the top of the sheet or inside any other block, or gives a token of the shared style
  sheet (`--good-tint`, `--line` ...) another value. A page sets the tokens of its index
  colour, and those as the theme works them out. No element of the frame has a `style`
  attribute, and neither has the body. A site's own additions go in a style sheet of
  their own and leave the frame alone.
- No style sheet follows a dark setting of the reader's system.
- Every page that is not a redirect loads the shared style sheet, before any other, has the
  masthead with the logo, says it is light only, and carries the index colour of the site
  (`index` in the configuration, read and checked by `scripts/sitebuild/theme.py`), with a
  terminal darker than the stage around it.

Standard library only.
"""

import argparse
import hashlib
import importlib.util
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urljoin, urlsplit

ROOT = Path(__file__).resolve().parents[1]
WHY = (
    "https://github.com/sentier-dev/sentier-bafu/blob/main/site/README.md#why-the-frame-is-as-it-is"
)
#: The classes of the frame. Only the shared style sheet sets rules for them.
FRAME = re.compile(
    r"\.(?:masthead(?:-in)?|logo|site-name|has-index|nav|repo|footer(?:-[a-z]+)?)(?![\w-])"
)
GREEN = (90.0, 170.0)  # the hue of "good", in degrees
WELL = 1.25  # the terminal against the stage around it, as a contrast ratio
NARROW = 68.0  # rem: below this the masthead may take a second row


def load_theme(root):
    """scripts/sitebuild/theme.py of the site, loaded by its path (it is a shared file)."""
    path = root / "scripts" / "sitebuild" / "theme.py"
    spec = importlib.util.spec_from_file_location("sentier_frame_theme", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


STRING = r'"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\''
COMMENT = re.compile(rf"({STRING})|/\*.*?(?:\*/|\Z)", re.S)
#: What ends a piece of a style sheet. A string or a url() is stepped over whole: what looks
#: like a bracket or a semicolon in one is text.
MARK = re.compile(rf"{STRING}|url\([^)\"']*\)|[{{}};]", re.S | re.I)


def strip_comments(css):
    return COMMENT.sub(lambda found: found.group(1) or "", css)


def digest(data):
    """The SHA-256 of a style sheet, the same whether its lines end as on Unix or Windows."""
    return hashlib.sha256(data.replace(b"\r\n", b"\n")).hexdigest()


def rules(css):
    """(condition, selector, declarations) for every rule of a style sheet, wherever it
    stands: at the top, inside an at-rule (@media, @supports, @layer, @container ...) or
    inside another rule. `condition` is the at-rules around it, and "" where there is none."""
    css, found, at = strip_comments(css), [], 0

    def block(condition, selector):
        """Read to the end of the block, collecting its own declarations and the rules in it."""
        nonlocal at
        declarations, piece = {}, at

        def declare(text):
            name, colon, value = text.partition(":")
            if colon:
                declarations[name.strip().lower()] = value.strip()

        while mark := MARK.search(css, at):
            at = mark.end()
            if mark.group() not in "{};":
                continue
            text, piece = css[piece : mark.start()].strip(), at
            if mark.group() == ";":
                declare(text)
                continue
            if mark.group() == "}":
                declare(text)
                break
            if text.lower().startswith("@scope"):
                inner = (condition, f"{selector} {text}".strip())  # it names what it styles
            elif text.startswith("@"):
                inner = (f"{condition} {text}".strip(), selector)
            elif "&" in text:
                inner = (condition, text.replace("&", selector))
            else:
                inner = (condition, f"{selector} {text}".strip())
            place = len(found)
            own = block(*inner)
            if inner[1] and own:
                found.insert(place, (*inner, own))
            piece = at
        else:
            declare(css[piece:])  # a sheet may end without closing its last block
        return declarations

    block("", "")
    while MARK.search(css, at):  # a bracket too many does not end the sheet
        block("", "")
    return found


def narrow_only(media):
    """Whether a rule applies only below the width where the masthead may take two rows."""
    found = re.search(r"@media[^@]*max-width:\s*([\d.]+)rem", media, re.I)
    return bool(found) and float(found.group(1)) < NARROW


def check_shared(css, theme):
    """What the shared style sheet must carry."""
    wrong, found = [], rules(css)

    def of(selector):
        return [(m, d) for m, s, d in found if selector in [x.strip() for x in s.split(",")]]

    band = [d for m, d in of(".has-index .masthead") if m == ""]
    if not any(re.fullmatch(r"4px solid var\(--index\)", d.get("border-top", "")) for d in band):
        wrong.append(
            "the band of the index colour over the masthead is gone "
            "(.has-index .masthead { border-top: 4px solid var(--index) })"
        )
    rows = of(".masthead-in")
    if not any(m == "" and d.get("display") == "flex" for m, d in rows):
        wrong.append("the masthead is no longer one flex row (.masthead-in { display: flex })")
    for media, declarations in rows:
        if declarations.get("flex-wrap", "nowrap") != "nowrap" and not narrow_only(media):
            wrong.append(
                f"the masthead wraps to a second row from {NARROW:g}rem up ({media or 'always'})"
            )
    widths = [(m, d["width"]) for m, d in of(".logo img") if "width" in d]
    if not widths:
        wrong.append("the logo has no width (.logo img { width: 7.5rem })")
    for media, width in widths:
        if width not in ("7.5rem", "120px"):
            wrong.append(
                f"the logo is {width} wide ({media or 'always'}); it stays at 120px, "
                "the smallest size the DdS design system allows on screen"
            )
    root = {}
    for media, declarations in of(":root"):
        if media == "":
            root.update(declarations)
    if root.get("color-scheme") != "light":
        wrong.append("the pages are no longer light only (:root { color-scheme: light })")
    tint = root.get("--good-tint", "")
    if not re.fullmatch(r"#[0-9a-fA-F]{6}", tint):
        wrong.append('the tint of "good" is not a colour (--good-tint)')
    else:
        degrees, strength = theme.hue(tint.lower())
        if not (GREEN[0] <= degrees <= GREEN[1]) or strength < 0.05:
            wrong.append(
                f'the tint of "good" is {tint}, hue {degrees:.0f} degrees: it is not green, '
                'and "good" must read as good'
            )
    return wrong


def shared_tokens(css):
    """The tokens of the frame: what the shared style sheet sets on :root. One it sets on a
    class (`--cols` of a listing) is an offer to the sites, and theirs to set."""
    found = rules(css)
    return {k for _, s, d in found if s.strip() == ":root" for k in d if k.startswith("--")}


def check_own(name, css, tokens=(), given=None):
    """A style sheet that is not the shared one: no rule for the frame, and no other value for
    one of its `tokens`. `given` is what a page may set of them, with the values: the colours
    the theme worked out."""
    wrong, given = [], given or {}
    for _, selector, declarations in rules(css):
        for token in sorted(set(tokens) & set(declarations)):
            if given.get(token[2:], "").lower() != declarations[token].lower():
                wrong.append(
                    f"{name} sets {token} of the shared style sheet ({selector.strip()[:80]}): "
                    "the frame takes its colours and sizes from there; use a name of your own"
                )
        hit = FRAME.search(selector)
        if hit:
            wrong.append(
                f"{name} sets a rule for the frame ({selector.strip()[:80]}): "
                "the frame is only in the shared style sheet"
            )
    return wrong


# Every way a style sheet can follow a dark setting of the reader's system: a dark media
# query, a negated light one, a color-scheme that offers dark, and light-dark().
DARK = re.compile(
    r"prefers-color-scheme\s*:\s*dark"
    r"|not\s*\(\s*prefers-color-scheme\s*:\s*light\s*\)"
    r"|color-scheme\s*:[^;}]*\bdark\b"
    r"|\blight-dark\s*\(",
    re.IGNORECASE,
)


def check_dark(name, css):
    hit = DARK.search(strip_comments(css))
    if hit:
        return [
            f"{name} follows a dark setting of the reader's system ({hit.group(0).strip()}): "
            "every Sentier site is light only"
        ]
    return []


class Page(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.classes, self.meta, self.styles, self.links = {}, {}, [], []
        self.html_class, self.logo, self.redirect, self._style = "", False, False, None
        self.base, self.styled, self._frame = "", [], None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "html":
            self.html_class = a.get("class") or ""
        for name in (a.get("class") or "").split():
            self.classes.setdefault(name, tag)
        # The frame's elements: one with a class of the frame, and everything inside it.
        framed = any(FRAME.fullmatch(f".{name}") for name in (a.get("class") or "").split())
        if self._frame:
            if tag == self._frame[0]:
                self._frame[1] += 1
        elif framed and tag not in ("html", "img"):  # html is the page; an img holds nothing
            self._frame = [tag, 1]
        if a.get("style") is not None and (framed or self._frame or tag == "body"):
            self.styled.append(f'<{tag} style="{a["style"][:60]}">')
        if tag == "base" and not self.base:
            self.base = a.get("href") or ""
        if tag == "meta":
            if (a.get("http-equiv") or "").lower() == "refresh":
                self.redirect = True
            if a.get("name"):
                self.meta[a["name"].lower()] = a.get("content") or ""
        if tag == "img" and (a.get("src") or "").endswith("dds-logo.svg"):
            self.logo = True
        if tag == "link" and "stylesheet" in (a.get("rel") or "").lower().split():
            self.links.append(a)
        if tag == "style":
            self._style = []

    def handle_data(self, data):
        if self._style is not None:
            self._style.append(data)

    def handle_endtag(self, tag):
        if self._frame and tag == self._frame[0]:
            self._frame[1] -= 1
            if not self._frame[1]:
                self._frame = None
        if tag == "style" and self._style is not None:
            self.styles.append("".join(self._style))
            self._style = None


def tokens(style):
    """The custom properties of a `:root{...}` rule the theme writes into a page."""
    out = {}
    for media, selector, declarations in rules(style):
        if media == "" and selector.strip() == ":root":
            out.update({k[2:]: v for k, v in declarations.items() if k.startswith("--")})
    return out


def linked(site, path, page, href):
    """The file of the site a page's link leads to, or None. A site does not say here under
    which address it is published, so a link from the root of the host (as 404.html needs)
    is looked up without its first folders."""
    here = "/" + path.relative_to(site).as_posix()
    address = urlsplit(urljoin(urljoin(here, page.base), href))
    if urlsplit(href).netloc:
        return None
    parts = [part for part in unquote(address.path).split("/") if part]
    for start in range(len(parts)):
        file = site.joinpath(*parts[start:])
        if file.is_file():
            return file
    return None


def check_links(name, site, path, page, shared):
    """Whether the page loads the shared style sheet, for every reader and before any other."""
    always = [
        a
        for a in page.links
        if (a.get("media") or "all").strip().lower() == "all"
        and "alternate" not in (a.get("rel") or "").lower().split()
        and "disabled" not in a
    ]
    files = [linked(site, path, page, a.get("href") or "") for a in always]
    if not any(file in shared for file in files):
        return [f"{name}: the page does not load the shared style sheet"]
    if files[0] not in shared:
        return [
            f"{name}: the page loads {always[0].get('href')} before the shared style sheet, "
            "which comes first"
        ]
    return []


def check(site, config, shared, root=ROOT):
    theme = load_theme(root)
    wrong = []
    try:
        colours = theme.read(json.loads(config.read_text(encoding="utf-8")))
    except ValueError as error:
        return [str(error)]
    if colours is None:
        wrong.append(
            f'{config}: the site has no index colour ("index"); every Sentier site has one'
        )
    shared_text = shared.read_text(encoding="utf-8")
    wanted = digest(shared.read_bytes())
    common = shared_tokens(shared_text)
    wrong += [f"{shared}: {line}" for line in check_shared(shared_text, theme)]
    sheets = sorted(site.rglob("*.css"))
    copies = {path for path in sheets if digest(path.read_bytes()) == wanted}
    if not copies:
        wrong.append(f"{site}: no style sheet of the built site is the shared one ({shared})")
    for path in sheets:
        text = path.read_text(encoding="utf-8")
        name = str(path.relative_to(site))
        wrong += check_dark(name, text)
        if path not in copies:
            wrong += check_own(name, text, common)
    pages = 0
    for path in sorted(site.rglob("*.html")):
        page = Page()
        page.feed(path.read_text(encoding="utf-8"))
        name = str(path.relative_to(site))
        if page.redirect:
            continue
        pages += 1
        if copies:
            wrong += check_links(name, site, path, page, copies)
        for element in page.styled:
            wrong.append(
                f"{name}: {element} styles an element of the frame: "
                "the frame is only in the shared style sheet"
            )
        if (
            page.classes.get("masthead") != "header"
            or "masthead-in" not in page.classes
            or not page.logo
        ):
            wrong.append(f"{name}: the masthead with the logo is missing")
        if page.meta.get("color-scheme") != "light":
            wrong.append(
                f"{name}: the page does not say it is light only "
                '(<meta name="color-scheme" content="light">)'
            )
        for style in page.styles:
            wrong += [
                f"{name}: {line}" for line in check_own("its <style>", style, common, colours)
            ]
            wrong += check_dark(f"{name} <style>", style)
        if colours:
            given = {}
            for style in page.styles:
                given.update(tokens(style))
            if "has-index" not in page.html_class.split():
                wrong.append(
                    f'{name}: the page does not carry the index colour (<html class="has-index">)'
                )
            elif given.get("index") != colours["index"]:
                wrong.append(
                    f"{name}: the page does not set the site's index colour {colours['index']}"
                )
            else:
                ratio = theme.contrast(
                    given.get("index-dark", "#000000"), given.get("stage-well", "#000000")
                )
                if ratio < WELL:
                    wrong.append(
                        f"{name}: the terminal ({given.get('stage-well')}) does not stand apart "
                        f"from the stage ({given.get('index-dark')}): {ratio:.2f} to 1, "
                        f"{WELL:g} is needed"
                    )
    if not pages:
        wrong.append(f"{site}: no pages")
    return wrong


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("site", type=Path)
    parser.add_argument("--config", type=Path, default=ROOT / "site" / "config.json")
    parser.add_argument("--shared", type=Path, default=ROOT / "site" / "style.css")
    args = parser.parse_args(argv)
    wrong = check(args.site, args.config, args.shared)
    if wrong:
        print(
            f"check_frame: the frame of the Sentier sites is broken in {len(wrong)} place(s):",
            file=sys.stderr,
        )
        for line in wrong[:60]:
            print(f"  {line}", file=sys.stderr)
        if len(wrong) > 60:
            print(f"  ... and {len(wrong) - 60} more", file=sys.stderr)
        print(
            f"\nThe frame is shared by every Sentier site, on purpose. Why: {WHY}\n"
            "Change it in sentier-bafu, in a pull request, never in one site's copy.",
            file=sys.stderr,
        )
        return 1
    print(f"check_frame: the frame holds on {args.site}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
