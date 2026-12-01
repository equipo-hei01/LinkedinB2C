"""Compara las tareas programadas que corren en este computador con su respaldo en el plugin.

Uso:
  python -X utf8 sincronia.py                       # informe
  python -X utf8 sincronia.py --copiar-desde-vivo ID  # el respaldo toma el cuerpo de la tarea viva (mantiene su encabezado)

Las tareas vivas están en ~/.claude/scheduled-tasks/<id>/SKILL.md; los respaldos, en la carpeta
"tareas" junto a este archivo. Compara solo el cuerpo (lo que va después del encabezado ---).
El horario (cron) no está en el archivo vivo: la tarea que llama a este script lo compara con
list_scheduled_tasks contra el campo "cron" de cada respaldo.
"""
import argparse
import os
import re
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
RESPALDO = AQUI / "tareas"
VIVO = Path(os.path.expanduser("~")) / ".claude" / "scheduled-tasks"


def leer(p):
    return p.read_text(encoding="utf-8").replace("\r\n", "\n")


def cuerpo(s):
    return re.sub(r"^---\n.*?\n---\n", "", s, count=1, flags=re.S).strip()


def encabezado(s):
    m = re.match(r"---\n.*?\n---\n", s, re.S)
    return m.group(0) if m else ""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--copiar-desde-vivo", metavar="ID")
    a = ap.parse_args()

    respaldos = {p.stem: p for p in RESPALDO.glob("*.md") if p.stem != "README"}

    if a.copiar_desde_vivo:
        tid = a.copiar_desde_vivo
        vivo = VIVO / tid / "SKILL.md"
        if tid not in respaldos or not vivo.exists():
            print(f"ERROR · no existe el respaldo o la tarea viva de {tid}")
            sys.exit(1)
        r = leer(respaldos[tid])
        nuevo = encabezado(r) + "\n" + cuerpo(leer(vivo)) + "\n"
        respaldos[tid].write_text(nuevo, encoding="utf-8", newline="\n")
        print(f"OK · {tid}: el respaldo tomó el cuerpo de la tarea viva")
        return

    iguales, distintas, sin_vivo = [], [], []
    for tid, p in sorted(respaldos.items()):
        vivo = VIVO / tid / "SKILL.md"
        if not vivo.exists():
            sin_vivo.append(tid)
        elif cuerpo(leer(p)) != cuerpo(leer(vivo)):
            distintas.append(tid)
        else:
            iguales.append(tid)
    for tid in distintas:
        print(f"DISTINTA · {tid}: la tarea viva y el respaldo no dicen lo mismo")
    for tid in sin_vivo:
        print(f"SIN TAREA VIVA · {tid}: hay respaldo pero no está instalada en este computador")
    print(f"Resumen: {len(iguales)} iguales · {len(distintas)} distintas · {len(sin_vivo)} sin tarea viva")
    sys.exit(1 if distintas else 0)


if __name__ == "__main__":
    main()
