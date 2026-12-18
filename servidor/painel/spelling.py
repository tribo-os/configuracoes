"""Motor local compartilhado pela API e pelo Code."""
import os
import subprocess


def review(engine, dictionary, tokens, personal_words):
    if len(tokens) > 256 or any(len(w)>80 or not w.replace("-", "").replace("'", "").isalpha() for w in tokens):
        raise ValueError("Lote inválido")
    personal = {w.casefold() for w in personal_words}
    result = {w: dict(valid=True, suggestions=[]) for w in tokens}
    words = [w for w in tokens if w.casefold() not in personal]
    if not words:
        return result
    try:
        output = subprocess.check_output(
            [str(engine), "-a", "-i", "UTF-8", "-d", str(dictionary)],
            input="".join("^" + word + "\n" for word in words), encoding="utf-8",
            stderr=subprocess.DEVNULL, timeout=6,
            env={"HOME": "/var/empty", "LANG": "C.UTF-8"},
            **({"user":"nobody", "group":"nobody", "extra_groups":[]} if os.getuid()==0 else {}))
    except (OSError, KeyError, subprocess.SubprocessError) as exc:
        raise RuntimeError( "Hunspell indisponível.") from exc
    records = output.partition("\n")[2].rstrip("\n").split("\n\n")
    if len(records) != len(words):
        raise RuntimeError( "Resposta incompleta do Hunspell.")
    for word, block in zip(words, records):
        for line in block.splitlines():
            if line.startswith(("&", "#", "?")):
                suggestions = line.partition(": ")[2]
                result[word] = dict(valid=False, suggestions=suggestions.split(", ")[:10] if suggestions else [])
                break
    return result
