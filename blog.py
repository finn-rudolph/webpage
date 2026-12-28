"""Converts a markdown file to a blog post: uv run blog.py uv run blog.py path/to/post.md blog/my-post/index.html

The markdown file may start with a header:

    ---
    date: Dec 25, 2026
    description: One sentence for search engines and link previews.
    image: preview.png
    ---

The image is for link previews and lies next to the html file.

Footnotes are written as [^name] in the text and "[^name]: ..." anywhere else.
Math is written as $...$ or $$...$$ and converted by Temml (run "npm install" once).
The pages keep the LaTeX source of each formula, for software that reads them.
"""

import re
import subprocess
import sys
from html import escape
from pathlib import Path
from urllib.parse import urljoin

from markdown_it import MarkdownIt
from mdit_py_plugins.dollarmath import dollarmath_plugin
from mdit_py_plugins.footnote import footnote_plugin
from mdit_py_plugins.front_matter import front_matter_plugin

SITE = "https://rudolph.fi/"

PAGE = """<!doctype html>
<html lang="en">
    <head>
        <meta charset="UTF-8" />
        <meta name="viewport" content="width=device-width, initial-scale=1.0" />
        <title>{title}</title>{preview}

        <link rel="stylesheet" href="/base.css" />
        <link rel="stylesheet" href="/blog.css" />{math_css}
        <link rel="icon" type="image/svg+xml" href="/milkyway.svg" />
    </head>
    <body>
        <main class="columns">
<a class="back" href="../">back</a>
<a class="home" href="/">home</a>
{body}
        </main>
    </body>
</html>
"""


PREVIEW = """
        <meta name="description" content="{description}" />
        <meta name="twitter:card" content="summary_large_image" />
        <meta property="og:title" content="{title}" />
        <meta property="og:description" content="{description}" />"""

PREVIEW_IMAGE = """
        <meta property="og:image" content="{image}" />"""


def strip_comments(self, tokens, i, options, env):
    return re.sub(r"<!--.*?(-->|\Z)", "", tokens[i].content, flags=re.DOTALL)


# The anchor names let blog.css place each note next to its reference.
def footnote_ref(self, tokens, i, options, env):
    n = tokens[i].meta["id"] + 1
    link = f'<sup><a href="#note-{n}">{n}</a></sup>'
    if tokens[i].meta["subId"] > 0:  # a repeated reference to the same note
        return link
    return f'<span id="ref-{n}" style="anchor-name: --ref-{n}">{link}</span>'


def footnote_open(self, tokens, i, options, env):
    n = tokens[i].meta["id"] + 1
    return (
        f'<li id="note-{n}" style="anchor-name: --note-{n}; '
        f'--ref: --ref-{n}; --previous: --note-{n - 1}">\n'
    )


def footnote_anchor(self, tokens, i, options, env):
    if tokens[i].meta["subId"] > 0:
        return ""
    n = tokens[i].meta["id"] + 1
    return f' <a class="to-text" href="#ref-{n}" aria-label="back to text">&uarr;</a>'


TEMML = """
const tex = require("fs").readFileSync(0, "utf8");
const displayMode = process.argv[1] === "true";
try {
    console.log(require("temml").renderToString(tex, { displayMode, throwOnError: true, annotate: true }));
} catch (error) {
    console.error(error.message);
    process.exit(1);
}
"""

MATH_CSS = """
        <link rel="stylesheet" href="/fonts/temml/Temml-Libertinus.css" />"""


def render_math(tex, options):
    result = subprocess.run(
        ["node", "-e", TEMML, str(options["display_mode"]).lower()],
        input=tex,
        capture_output=True,
        encoding="utf-8",
        cwd=Path(__file__).parent,  # where node_modules is
    )
    if result.returncode != 0:
        sys.exit(f"cannot convert ${tex}$:\n{result.stderr}")
    return result.stdout.strip()


md = MarkdownIt("commonmark").enable("table")
md.use(footnote_plugin).use(front_matter_plugin)
# Without spaces and digits next to the dollar signs, "$5 and $10" is not math.
md.use(dollarmath_plugin, allow_space=False, allow_digits=False, renderer=render_math)
md.add_render_rule("html_block", strip_comments)
md.add_render_rule("html_inline", strip_comments)
md.add_render_rule("footnote_ref", footnote_ref)
md.add_render_rule("footnote_block_open", lambda *_: '<ol class="notes side">\n')
md.add_render_rule("footnote_block_close", lambda *_: "</ol>\n")
md.add_render_rule("footnote_open", footnote_open)
md.add_render_rule("footnote_anchor", footnote_anchor)

# Requiring .html keeps swapped arguments from overwriting the markdown file.
if len(sys.argv) != 3 or not sys.argv[2].endswith(".html"):
    sys.exit("usage: uv run blog.py <source>.md <dest>.html")
source, dest = Path(sys.argv[1]), Path(sys.argv[2])

env = {}
tokens = md.parse(source.read_text(encoding="utf-8"), env)

header = {}
if tokens and tokens[0].type == "front_matter":
    for line in tokens[0].content.splitlines():
        key, _, value = line.partition(":")
        header[key.strip()] = value.strip()

title = source.stem
for heading, text in zip(tokens, tokens[1:]):
    if heading.type == "heading_open" and heading.tag == "h1":
        title = "".join(t.content for t in text.children if t.type in ("text", "code_inline"))
        break

body = md.renderer.render(tokens, md.options, env)
# keep punctuation on the same line as the formula before it
body = re.sub(
    r'(<span class="math inline">(?:(?!</span>).)*</span>)([.,;:!?)]+)',
    r'<span class="nowrap">\1\2</span>',
    body,
    flags=re.DOTALL,
)
if "date" in header:
    date = f'</h1>\n<p class="date">Finn Rudolph | {escape(header["date"])}</p>'
    body = body.replace("</h1>", date, 1)

dest.parent.mkdir(parents=True, exist_ok=True)
math_css = MATH_CSS if "<math" in body else ""
preview = ""
if header.get("description"):
    preview = PREVIEW.format(title=escape(title), description=escape(header["description"]))
if header.get("image"):  # previews need the full address
    path = dest.resolve().relative_to(Path(__file__).resolve().parent)
    image = urljoin(SITE + path.as_posix(), header["image"])
    preview += PREVIEW_IMAGE.format(image=escape(image))
page = PAGE.format(title=escape(title), preview=preview, math_css=math_css, body=body)
dest.write_text(page, encoding="utf-8")
print(f"wrote {dest}")
