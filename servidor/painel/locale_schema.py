from typing import Literal
from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field, field_validator

Language = Literal["pt-BR", "en-US", "es-ES"]
Code = Literal["pt-BR", "en-US", "es-ES", "pt-PT", "fr-FR", "de-DE"]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Preferences(Input):
    language: Language | None = None
    format: Code | None = None
    seconds: bool = False
    hour12: bool = False


class RegionalState(Preferences):
    zone: str
    now: datetime


class ManualClock(Input):
    local_time: datetime
    zone: str = Field(max_length=80)

    @field_validator("local_time")
    @classmethod
    def naive_local(cls, value):
        if value.tzinfo or not 2000 <= value.year <= 2099:
            raise ValueError("Use uma data local entre 2000 e 2099.")
        return value


class SpellPreferences(Input):
    enabled: bool = True
    monaco: bool = True
    words: list[str] = Field(default_factory=list, max_length=2000)

    @field_validator("words")
    @classmethod
    def valid_words(cls, words):
        for word in words:
            if not word or len(word)>80 or not word.replace("-", "").replace("'", "").isalpha():
                raise ValueError("Palavra inválida")
        return sorted(set(words), key=str.casefold)


class SpellState(SpellPreferences):
    installed: list[Code]
    engine: bool


class Check(Input):
    language: Code
    word: str = Field(min_length=1, max_length=80)

    @field_validator("word")
    @classmethod
    def valid_word(cls, word):
        SpellPreferences.valid_words([word])
        return word


class Verdict(BaseModel):
    valid: bool
    suggestions: list[str]


class SystemInfo(BaseModel):
    host: str
    release: str
    arch: str
    cpus: int | None
    memory: int | None
    total: int
    free: int
