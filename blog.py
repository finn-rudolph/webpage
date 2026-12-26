"""Converts a markdown file to a blog post: uv run blog.py uv run blog.py path/to/post.md blog/my-post/index.html

The markdown file may start with a header:

    ---
    date: Dec 25, 2026
    ---

Footnotes are written as [^name] in the text and "[^name]: ..." anywhere else.
"""

import re
import sys
from html import escape
from pathlib import Path

from markdown_it import MarkdownIt
from mdit_py_plugins.footnote import footnote_plugin
from mdit_py_plugins.front_matter import front_matter_plugin

PAGE = """<!doctype html>
<html lang="en">
    <head>
        <meta charset="UTF-8" />
        <meta name="viewport" content="width=device-width, initial-scale=1.0" />
        <title>{title}</title>

        <link rel="stylesheet" href="/base.css" />
        <link rel="stylesheet" href="/blog.css" />
        <link rel="icon" type="image/svg+xml" href="/milkyway.svg" />
    </head>
    <body>
        <main class="columns">
<a class="home" href="/">home</a>
{body}
        </main>
    </body>
</html>
"""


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
    return f' <a class="to-text" href="#ref-{n}" aria-label="back to text">&#8617;&#xFE0E;</a>'


md = MarkdownIt("commonmark").enable("table")
md.use(footnote_plugin).use(front_matter_plugin)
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
if "date" in header:
    date = f'</h1>\n<p class="date">{escape(header["date"])}</p>'
    body = body.replace("</h1>", date, 1)

dest.parent.mkdir(parents=True, exist_ok=True)
dest.write_text(PAGE.format(title=escape(title), body=body), encoding="utf-8")
print(f"wrote {dest}")
