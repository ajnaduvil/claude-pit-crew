"""Coding CLIs the pit crew can use. One module per CLI; see references/adding-a-cli.md."""

from . import grok

BACKENDS = {grok.NAME: grok}
DEFAULT = grok.NAME
