#!/usr/bin/env python3
"""
Liga o Clode ao Claude Code.

    python3 install.py            # instala para o utilizador (~/.claude/settings.json)
    python3 install.py --projeto  # instala só neste projeto (./.claude/settings.json)
    python3 install.py --remover  # desfaz

Faz sempre uma cópia de segurança do settings.json antes de lhe mexer, e
preserva os hooks que já lá estejam.
"""

import argparse
import json
import os
import shutil
import sys
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
HOOK = os.path.join(AQUI, "hook.py")
MARCA = "--clode"  # bandeira que pomos no comando para reconhecer os nossos hooks

EVENTOS = [
    ("SessionStart", None),
    ("UserPromptSubmit", None),
    ("PreToolUse", "*"),
    ("PostToolUse", "*"),
    ("Notification", None),
    ("Stop", None),
    ("SessionEnd", None),
]


def comando():
    py = sys.executable or "python3"
    return '"%s" "%s" %s' % (py, HOOK, MARCA)


def carregar(caminho):
    if not os.path.exists(caminho):
        return {}
    try:
        with open(caminho, "r", encoding="utf-8") as f:
            texto = f.read().strip()
        return json.loads(texto) if texto else {}
    except ValueError:
        print("O ficheiro %s não é JSON válido. Corrige-o primeiro." % caminho)
        sys.exit(1)


def guardar(caminho, dados):
    os.makedirs(os.path.dirname(caminho), exist_ok=True)
    if os.path.exists(caminho):
        backup = "%s.backup-%s" % (caminho, time.strftime("%Y%m%d-%H%M%S"))
        shutil.copy2(caminho, backup)
        print("Cópia de segurança em %s" % backup)
    with open(caminho, "w", encoding="utf-8") as f:
        json.dump(dados, f, indent=2, ensure_ascii=False)
        f.write("\n")


def e_nosso(h):
    cmd = str(h.get("command", "")) if isinstance(h, dict) else ""
    return MARCA in cmd or cmd.endswith('"%s"' % HOOK)


def limpar(cfg):
    """Tira os nossos hooks e deixa os dos outros em paz."""
    hooks = cfg.get("hooks")
    if not isinstance(hooks, dict):
        return cfg
    for evento in list(hooks.keys()):
        grupos = hooks.get(evento)
        if not isinstance(grupos, list):
            continue
        novos = []
        for g in grupos:
            if not isinstance(g, dict):
                novos.append(g)
                continue
            lista = [h for h in g.get("hooks", []) if not e_nosso(h)]
            if lista:
                g = dict(g, hooks=lista)
                novos.append(g)
        if novos:
            hooks[evento] = novos
        else:
            del hooks[evento]
    if not hooks:
        cfg.pop("hooks", None)
    return cfg


def instalar(cfg):
    cfg = limpar(cfg)
    hooks = cfg.setdefault("hooks", {})
    cmd = comando()
    for evento, matcher in EVENTOS:
        grupo = {"hooks": [{"type": "command", "command": cmd}]}
        if matcher:
            grupo["matcher"] = matcher
        hooks.setdefault(evento, []).append(grupo)
    return cfg


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--projeto", action="store_true",
                   help="instalar só neste projeto, em ./.claude/settings.json")
    p.add_argument("--remover", action="store_true", help="desinstalar os hooks")
    args = p.parse_args()

    if args.projeto:
        caminho = os.path.join(os.getcwd(), ".claude", "settings.json")
    else:
        caminho = os.path.join(os.path.expanduser("~"), ".claude", "settings.json")

    cfg = carregar(caminho)
    cfg = limpar(cfg) if args.remover else instalar(cfg)
    guardar(caminho, cfg)

    if args.remover:
        print("Hooks removidos de %s" % caminho)
    else:
        print("Hooks instalados em %s" % caminho)
        print("\nAgora abre outro terminal e corre:")
        print("    python3 %s" % os.path.join(AQUI, "buddy.py"))
        print("\nAtenção: as sessões do Claude Code que já estejam abertas")
        print("só apanham os hooks novos depois de reiniciadas.")


if __name__ == "__main__":
    main()
