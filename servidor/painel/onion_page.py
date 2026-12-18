"""Conteúdo estático local. Não aceita arquivos, URLs, scripts ou atributos."""
from html import escape
from html.parser import HTMLParser
from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field


class StaticSource(BaseModel):
    model_config = ConfigDict(extra='forbid')
    html: str | None = Field(default=None, min_length=1, max_length=32768)


class Markup(HTMLParser):
    tags = set('h1 h2 h3 h4 h5 h6 p main section article header footer strong b i em ul ol li blockquote pre code hr br div span small'.split())

    def __init__(self):
        super().__init__()
        self.parts = []
        self.stack = []

    def handle_starttag(self, tag, attrs):
        if tag not in self.tags or attrs or len(self.stack) >= 32:
            raise ValueError()
        self.parts.append('<'+tag+'>')
        if tag not in ('br', 'hr'):
            self.stack.append(tag)

    def handle_endtag(self, tag):
        if tag in ('br','hr'):
            return
        if not self.stack or self.stack.pop() != tag:
            raise ValueError()
        self.parts.append('</'+tag+'>')

    def handle_data(self, data):
        self.parts.append(escape(data))


def static_page(source):
    if source is None:
        from .onion_service import PAGE
        return PAGE
    parser = Markup()
    try:
        parser.feed(source)
        parser.close()
        body = ''.join(parser.parts)
        if parser.stack or not body.strip():
            raise ValueError()
        return ('<!doctype html><html lang="pt-BR"><meta charset="utf-8"><title>DarkNode</title>'
                '<body style="margin:5vw auto;padding:0 1rem;max-width:48rem;font:18px/1.6 system-ui;'
                'overflow-wrap:anywhere;background:#101924;color:#eef6ff">'+body+'</body></html>').encode()
    except (ValueError, AssertionError):
        raise HTTPException(422, 'Use HTML simples com tags fechadas e sem atributos.')
