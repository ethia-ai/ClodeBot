#!/usr/bin/env python3
"""
Ponte entre o Claude Code e o Clode.

O Claude Code chama este script em cada hook e passa um JSON pelo stdin.
Nós reduzimos esse JSON ao mínimo e acrescentamos uma linha ao ficheiro
~/.clode/events.jsonl, que o boneco vai lendo.

Regras de ouro:
  - nunca falhar (um hook que rebenta estraga a sessão do Claude Code)
  - nunca demorar (isto corre antes de cada ferramenta)
  - nunca escrever nada no stdout (o Claude Code lê o stdout dos hooks)
"""

import json
import os
import re
import subprocess
import sys
import time

BUDDY_DIR = os.path.join(os.path.expanduser("~"), ".clode")
EVENTS_FILE = os.path.join(BUDDY_DIR, "events.jsonl")
CONFIG_FILE = os.path.join(BUDDY_DIR, "config.json")
PID_FILE = os.path.join(BUDDY_DIR, "buddy.pid")
MAX_BYTES = 512 * 1024


def _autostart_ligado():
    """Le a preferencia gravada pelo buddy.py. Por omissao, ligado."""
    try:
        with open(CONFIG_FILE, "r", encoding="utf-8") as f:
            cfg = json.load(f)
        return bool(cfg.get("autostart", True))
    except Exception:
        return True


def _pid_vivo(pid):
    try:
        os.kill(pid, 0)
        return True
    except Exception:
        return False


def _ja_a_correr():
    """Ve se ja existe um Clode vivo, atraves do ficheiro de bloqueio que
    o proprio buddy.py escreve ao arrancar."""
    try:
        with open(PID_FILE, "r", encoding="utf-8") as f:
            pid = int(f.read().strip())
        return _pid_vivo(pid)
    except Exception:
        return False


def _arrancar_clode():
    """Lanca o buddy.py em segundo plano, sem terminal nenhum agarrado.
    Usa o mesmo Python que esta a correr este hook — e o que a pessoa
    escolheu quando instalou (ver install.py), por isso ja sabemos que
    tem o Tkinter a funcionar."""
    aqui = os.path.dirname(os.path.abspath(__file__))
    buddy_py = os.path.join(aqui, "buddy.py")
    if not os.path.isfile(buddy_py):
        return
    try:
        kwargs = {
            "stdin": subprocess.DEVNULL,
            "stdout": subprocess.DEVNULL,
            "stderr": subprocess.DEVNULL,
        }
        if os.name == "posix":
            kwargs["start_new_session"] = True
        else:
            # Windows: destaca do processo do hook, sem janela de consola
            kwargs["creationflags"] = getattr(subprocess, "DETACHED_PROCESS", 0)
        subprocess.Popen([sys.executable, buddy_py], **kwargs)
    except Exception:
        pass


DEBUG_FILE = os.path.join(BUDDY_DIR, "debug.jsonl")
DEBUG_MAX_BYTES = 1 * 1024 * 1024


def _capturar_debug(nome, dados):
    """So grava quando a pessoa liga CLODE_DEBUG=1 no terminal antes de
    abrir o Claude Code. Serve so para inspeccionar, uma vez, os campos
    reais que cada hook manda — nunca fica ligado por omissao, porque
    grava tudo, incluindo coisas que o resto do Clode nunca guarda
    (ver README, secção de privacidade)."""
    if os.environ.get("CLODE_DEBUG") != "1":
        return
    try:
        os.makedirs(BUDDY_DIR, exist_ok=True)
        try:
            if os.path.getsize(DEBUG_FILE) > DEBUG_MAX_BYTES:
                os.replace(DEBUG_FILE, DEBUG_FILE + ".1")
        except OSError:
            pass
        linha = {"ts": time.time(), "event": nome, "dados": dados}
        with open(DEBUG_FILE, "a", encoding="utf-8") as f:
            f.write(json.dumps(linha, ensure_ascii=False, default=str) + "\n")
    except Exception:
        pass


def main():
    bruto = ""
    try:
        if not sys.stdin.isatty():
            bruto = sys.stdin.read()
    except Exception:
        pass

    dados = {}
    try:
        dados = json.loads(bruto) if bruto.strip() else {}
    except Exception:
        dados = {}

    nome = (
        dados.get("hook_event_name")
        or next((a for a in sys.argv[1:] if not a.startswith("-")), "")
        or "Unknown"
    )

    _capturar_debug(nome, dados)

    evento = {
        "ts": time.time(),
        "event": nome,
        "tool": dados.get("tool_name"),
        "session": (dados.get("session_id") or "")[:8],
        "cwd": os.path.basename(dados.get("cwd") or os.getcwd()),
    }

    # a Notification traz uma mensagem própria, vale a pena guardá-la
    msg = dados.get("message")
    if isinstance(msg, str) and msg:
        evento["msg"] = msg[:200]

    # no UserPromptSubmit, o Claude Code manda o texto pedido em "prompt".
    # Duas coisas podem vir aqui: um pedido a serio, que guardamos so um
    # bocadinho para dar nome a sessao no balao do projecto; ou uma
    # notificacao sintetica de que uma tarefa em segundo plano terminou
    # (ver abaixo). Nunca as duas ao mesmo tempo, senao o balao mostrava
    # o XML da notificacao como se fosse o teu pedido.
    if nome == "UserPromptSubmit":
        prompt = dados.get("prompt")
        if isinstance(prompt, str) and prompt.strip().startswith("<task-notification>"):
            # O Claude Code avisa que uma tarefa em segundo plano
            # terminou injectando esta mensagem sintetica:
            #   <task-notification>
            #   <task-id>...</task-id>
            #   <status>completed</status>
            #   <summary>...</summary>
            #   </task-notification>
            # Confirmado com dados reais. So extraimos o id e o estado;
            # o <summary> nunca e guardado, pode conter o comando original.
            m_id = re.search(r"<task-id>([^<]+)</task-id>", prompt)
            m_estado = re.search(r"<status>([^<]+)</status>", prompt)
            if m_id and m_estado:
                evento["tarefa_notificacao"] = {
                    "id": m_id.group(1).strip(),
                    "estado": m_estado.group(1).strip(),
                }
        elif isinstance(prompt, str) and prompt.strip():
            evento["prompt"] = prompt.strip()[:80]

    # Quando o Bash lanca algo em segundo plano, a resposta traz um campo
    # dedicado, "backgroundTaskId" (confirmado com dados reais). E muito
    # mais fiavel do que procurar frases no texto, que mudam com o idioma
    # e com a versao. So guardamos um sim/nao, nunca a resposta em si.
    if nome == "PostToolUse":
        resposta = dados.get("tool_response")
        if isinstance(resposta, dict) and resposta.get("backgroundTaskId"):
            evento["background"] = True
            # guardamos o id em si (uma string curta e opaca, tipo
            # "b87z7f7ll", nada sensivel) para depois conseguirmos
            # cruzar com a notificacao de conclusao, que traz o mesmo id
            evento["background_id"] = str(resposta["backgroundTaskId"])
        elif dados.get("tool_name") == "Bash":
            # Ha um segundo tipo de segundo plano que o Claude Code NAO
            # acompanha: quando o proprio comando se destaca com nohup ou
            # com um & no fim. Nesses casos o Bash devolve controlo logo e
            # nao ha backgroundTaskId nenhum, mas fica mesmo um processo
            # a correr. Inspeccionamos o texto do comando so para decidir
            # isto; o texto e descartado a seguir, nunca e guardado.
            entrada = dados.get("tool_input")
            cmd = entrada.get("command") if isinstance(entrada, dict) else None
            if isinstance(cmd, str):
                limpo = cmd.strip()
                if "nohup " in limpo or limpo.endswith("&"):
                    evento["background"] = True

    try:
        os.makedirs(BUDDY_DIR, exist_ok=True)
        # rotação simples: cria inode novo, o leitor deteta e recomeça
        try:
            if os.path.getsize(EVENTS_FILE) > MAX_BYTES:
                os.replace(EVENTS_FILE, EVENTS_FILE + ".1")
        except OSError:
            pass
        with open(EVENTS_FILE, "a", encoding="utf-8") as f:
            f.write(json.dumps(evento, ensure_ascii=False) + "\n")
    except Exception:
        pass

    if nome == "SessionStart":
        try:
            if _autostart_ligado() and not _ja_a_correr():
                _arrancar_clode()
        except Exception:
            pass


if __name__ == "__main__":
    try:
        main()
    except Exception:
        pass
    # o Claude Code interpreta código de saída diferente de 0 como bloqueio
    sys.exit(0)
