"""Small, escaped renderer for the local documentation's Markdown subset."""

import html
import re
from markupsafe import Markup


def render_document(source, routes):
    def inline(value):
        value = html.escape(value)
        def link(match):
            label, target = match.groups()
            # Only link registered documentation, never arbitrary schemes/files.
            route = routes.get(target)
            return f'<a href="{html.escape(route, quote=True)}">{label}</a>' if route else label
        value = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", link, value)
        value = re.sub(r"`([^`]+)`", r"<code>\1</code>", value)
        return re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", value)

    lines, output, index = source.splitlines(), [], 0
    while index < len(lines):
        line = lines[index]
        if line.startswith("```"):
            index += 1
            code = []
            while index < len(lines) and not lines[index].startswith("```"):
                code.append(lines[index])
                index += 1
            output.append("<pre><code>" + html.escape("\n".join(code)) + "</code></pre>")
        elif not line.strip():
            pass
        elif re.match(r"^#{1,6} ", line):
            title = re.match(r"^(#{1,6}) (.*)", line)
            level = len(title[1])
            output.append(f"<h{level}>{inline(title[2])}</h{level}>")
        elif line.startswith("|"):
            rows = []
            while index < len(lines) and lines[index].startswith("|"):
                cells = lines[index].strip("|").split("|")
                if not all(re.fullmatch(r"\s*:?-+:?\s*", cell) for cell in cells):
                    rows.append(cells)
                index += 1
            output.append('<div class="table-scroll"><table>')
            for number, row in enumerate(rows):
                tag = "th" if number == 0 else "td"
                output.append("<tr>" + "".join(f"<{tag}>{inline(cell.strip())}</{tag}>" for cell in row) + "</tr>")
            output.append("</table></div>")
            continue
        elif re.match(r"^(?:- |\d+\. )", line):
            output.append("<p>" + inline(line) + "</p>")
        else:
            paragraph = [line]
            index += 1
            while (index < len(lines) and lines[index].strip()
                   and not re.match(r"^(?:#|\||```|- |\d+\. )", lines[index])):
                paragraph.append(lines[index])
                index += 1
            output.append("<p>" + inline(" ".join(paragraph)) + "</p>")
            continue
        index += 1
    return Markup("\n".join(output))
