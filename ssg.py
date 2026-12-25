"""Generates an index.html next to every contents.json in pictures/."""

from json import loads
from pathlib import Path

ROOT = Path(__file__).parent / "pictures"

PAGE = """<!doctype html>
<html lang="en">
    <head>
        <meta charset="UTF-8" />
        <meta name="viewport" content="width=device-width, initial-scale=1.0" />
        <title>{title}</title>

        <link rel="preconnect" href="https://fonts.googleapis.com" />
        <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />

        <link rel="stylesheet" href="/base.css" />
        <link rel="stylesheet" href="/pictures.css" />
        <link rel="icon" type="image/svg+xml" href="/milkyway.svg" />
    </head>
    <body>
        <main>
            <div class="content">
                <div>
                    {nav}
                </div>
                <h1>{title}</h1>
                <div class="container">
{pictures}
                </div>
            </div>
        </main>
    </body>
</html>
"""

PICTURE = """\
                    <div class="img-with-caption">
                        {image}
                        {caption}
                    </div>"""


def render_picture(pic):
    image = f'<img src="{pic["file"]}" />'
    if "link" in pic:
        # a cover image, linking to the gallery in the subdirectory `link`
        href = f'{pic["link"]}/'
        image = f'<a href="{href}">{image}</a>'
        caption = f'<a class="link-arrow" href="{href}">{pic["caption"]}</a>'
    else:
        caption = f'<p>{pic["location"]} | {pic["date"]}</p>'
    return PICTURE.format(image=image, caption=caption)


for path in ROOT.rglob("contents.json"):
    contents = loads(path.read_text(encoding="utf-8"))

    nav = '<a class="home" href="/">home</a>'
    if path.parent != ROOT:
        nav = f'<a class="back" href="../">back</a>\n{" " * 20}{nav}'

    page = PAGE.format(
        title=contents["title"],
        nav=nav,
        pictures="\n".join(map(render_picture, contents["pictures"])),
    )
    path.with_name("index.html").write_text(page, encoding="utf-8")
