"""Chequeo automático de mensajes privados antes de mostrárselos al usuario.

Uso:
  python -X utf8 dmcheck.py ARCHIVO [--primer] [--nota]
  python -X utf8 dmcheck.py --texto "Hola Ana, ..." [--primer] [--nota]

ARCHIVO puede traer:
  - mensajes separados por una línea que solo tiene ---
  - una tabla Markdown con una columna "Mensaje" (los saltos de línea marcados con " / ")
  - un solo mensaje
--primer: primeros mensajes y bienvenidas A (sin links).
--nota: notas de invitación (máximo 200 caracteres).
Sale con código 1 si hay algún ERROR.
"""
import argparse
import re
import sys
import unicodedata
from collections import Counter
from pathlib import Path

VOCAB = []  # se llena con --prohibidas (palabras que marca.md no quiere)
PROHIBIDAS = [
    "vi tu perfil", "vi que viste", "viste mi perfil", "vi que te gustó", "vi que te gusto",
    "me encantó tu perfil", "me encanto tu perfil", "espero que estés bien", "espero que estes bien",
    "espero que te encuentres bien", "te interesa la formación", "te interesa la formacion",
    "te interesa el curso", "te interesa el programa", "cualquier cosa me dices", "quedo atenta",
    "solo quería saber cómo va", "pudiste verlo", "te escribo de nuevo",
]
YO = {"yo", "mi", "mis", "me", "nosotros", "nuestro", "nuestra", "nuestros", "nuestras", "conmigo"}
TU = {"tú", "tu", "tus", "te", "ti", "contigo", "usted", "tuyo", "tuya"}


def mensajes_de(texto):
    texto = texto.replace("\r\n", "\n")
    if re.search(r"^\|.*\bMensaje\b.*\|\s*$", texto, re.M | re.I):
        lineas = texto.split("\n")
        out = []
        cab = None
        for l in lineas:
            if not l.strip().startswith("|"):
                cab = None if not l.strip() else cab
                continue
            celdas = [c.strip() for c in l.strip().strip("|").split("|")]
            if cab is None:
                cab = [c.lower() for c in celdas]
                continue
            if set(l.replace("|", "").strip()) <= set("-: "):
                continue
            idx = next((i for i, c in enumerate(cab) if "mensaje" in c), None)
            if idx is not None and idx < len(celdas) and celdas[idx]:
                out.append(celdas[idx].replace(" / ", "\n"))
        if out:
            return out
    partes = [p.strip() for p in re.split(r"^\s*---\s*$", texto, flags=re.M)]
    return [p for p in partes if p]


def plano(s):
    return unicodedata.normalize("NFKC", s)


def saludo_norm(primera):
    toks = re.findall(r"[¡!¿?]?[\wáéíóúñÁÉÍÓÚÑ]+[!?,.]?", primera)
    keep = [t for i, t in enumerate(toks) if i == 0 or not t.lstrip("¡¿")[:1].isupper()]
    return " ".join(keep).lower().strip(" ,.")


def revisar(msgs, primer=False, nota=False):
    resultados = []
    saludos = Counter()
    cierres = Counter()
    info = []
    for m in msgs:
        t = plano(m).strip()
        lineas = [l for l in t.split("\n") if l.strip()]
        s = saludo_norm(lineas[0]) if lineas else ""
        c = lineas[-1].strip().lower() if len(lineas) > 1 and len(lineas[-1]) <= 45 else ""
        saludos[s] += 1
        if c:
            cierres[c] += 1
        info.append((t, lineas, s, c))

    for n, (t, lineas, s, c) in enumerate(info, 1):
        low = t.lower()
        err, av = [], []
        v = [w for w in VOCAB if w in low]
        if v:
            err.append("palabra que la marca no usa (" + ", ".join(v) + ") (marca.md)")
        p = [w for w in PROHIBIDAS if w in low]
        if p:
            err.append("frase prohibida: " + ", ".join(p))
        if any(re.match(r"^\s*([-•*]|\d+[.)])\s+", l) for l in lineas):
            err.append("viñetas o lista en un DM")
        if t.count("?") > 1:
            err.append(f"{t.count('?')} preguntas: deja una sola")
        if primer and re.search(r"https?://|www\.", low):
            err.append("link en un primer mensaje o bienvenida A")
        if nota and len(t) > 200:
            err.append(f"nota de invitación de {len(t)} caracteres (máximo 200)")
        if s and saludos[s] > 2:
            err.append(f'el mismo saludo ("{s}") en {saludos[s]} mensajes de la tanda')
        if c and cierres[c] > 2:
            err.append(f'la misma despedida ("{c}") en {cierres[c]} mensajes de la tanda')
        if not nota and len(t) > 600:
            av.append(f"{len(t)} caracteres: ¿se puede decir en menos?")
        palabras = re.findall(r"[\wáéíóúñ]+", low)
        yo = sum(1 for w in palabras if w in YO)
        tu = sum(1 for w in palabras if w in TU)
        if yo > tu + 2:
            av.append(f"habla más del usuario ({yo}) que de la persona ({tu})")
        resultados.append((n, lineas[0][:60] if lineas else "", err, av))
    return resultados


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("archivo", nargs="?")
    ap.add_argument("--texto")
    ap.add_argument("--primer", action="store_true")
    ap.add_argument("--nota", action="store_true")
    ap.add_argument("--prohibidas", default="", help="palabras separadas por comas")
    a = ap.parse_args()
    VOCAB.extend([w.strip().lower() for w in a.prohibidas.split(",") if w.strip()])
    if a.texto:
        msgs = [a.texto.replace(" / ", "\n")]
    elif a.archivo:
        msgs = mensajes_de(Path(a.archivo).read_text(encoding="utf-8"))
    else:
        ap.error("falta ARCHIVO o --texto")
    if not msgs:
        print("ERROR · no encontré mensajes en el archivo")
        sys.exit(1)
    res = revisar(msgs, a.primer, a.nota)
    errores = 0
    for n, inicio, err, av in res:
        estado = "CORREGIR" if err else "OK"
        print(f"#{n} {estado} · {inicio}")
        for e in err:
            print(f"   ERROR  {e}")
        for x in av:
            print(f"   AVISO  {x}")
        errores += len(err)
    print(f"Resumen: {len(res)} mensajes · {errores} errores")
    sys.exit(1 if errores else 0)


if __name__ == "__main__":
    main()
