"""Renders an item's Markdown notes to HTML.

Raw HTML in the notes is escaped, not passed through: this is the replacement for the removed
safe_mode that Python-Markdown's 3.0 release notes describe (deregister the html_block
preprocessor and the html inline pattern).
"""

import markdown
from markdown.extensions import Extension


class EscapeHtml(Extension):
    def extendMarkdown(self, md):
        md.preprocessors.deregister("html_block")
        md.inlinePatterns.deregister("html")


def notes_html(text):
    return markdown.markdown(text, extensions=[EscapeHtml()])
