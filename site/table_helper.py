"""Shared accessible, keyboard-focusable scrollable table renderer."""

import html
import re


def _caption_slug(text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return f"table-{slug or 'data'}"


def render_table(
    caption: str,
    headers: list[str],
    rows: list[list[str]],
    *,
    caption_id: str | None = None,
    plain: bool = False,
    stack: bool = False,
    hide_caption: bool = False,
) -> str:
    """Render a semantic HTML table wrapped in a keyboard-focusable scroll region.

    Parameters
    ----------
    caption:
        Accessible table title rendered inside ``<caption>`` and referenced by
        the wrapper's ``aria-labelledby``.
    headers:
        Column header labels (may contain inline HTML entities/markup).
    rows:
        Table body rows of cell strings (may contain inline HTML).
    caption_id:
        Optional unique ``id`` for the ``<caption>``. Derived deterministically
        from ``caption`` when omitted.
    plain:
        If True, adds ``plain-table`` class so row 1 is not highlighted green.
    stack:
        If True, adds ``stack`` class and ``data-l`` cell attributes for the
        home page's responsive mobile card layout.
    hide_caption:
        If True, applies ``sr-only`` to ``<caption>`` (use when an adjacent
        heading already states the exact table title).
    """
    cid = caption_id or _caption_slug(caption)
    classes = []
    if stack:
        classes.append("stack")
    if plain:
        classes.append("plain-table")
    class_attr = f' class="{" ".join(classes)}"' if classes else ""
    cap_class = ' class="sr-only"' if hide_caption else ""

    th = "".join(f'<th scope="col">{h}</th>' for h in headers)
    if stack:
        tr = "".join(
            "<tr>"
            + "".join(
                f'<td data-l="{html.escape(h, quote=True)}">{c}</td>'
                for h, c in zip(headers, r)
            )
            + "</tr>"
            for r in rows
        )
    else:
        tr = "".join(
            "<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>"
            for r in rows
        )

    esc_cid = html.escape(cid, quote=True)
    esc_caption = html.escape(caption)
    return (
        f'<div class="table-wrap" role="region" tabindex="0" aria-labelledby="{esc_cid}">'
        f"<table{class_attr}>"
        f'<caption id="{esc_cid}"{cap_class}>{esc_caption}</caption>'
        f"<thead><tr>{th}</tr></thead>"
        f"<tbody>{tr}</tbody>"
        f"</table></div>"
    )
