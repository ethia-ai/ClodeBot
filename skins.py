# -*- coding: utf-8 -*-
"""
Sistema de skins do Clode.

Uma skin é uma pasta com um `skin.json` e uns quantos PNG. O boneco que vem
de origem não é uma skin: é desenhado a código no buddy.py, para que o projeto
funcione mesmo sem ficheiro nenhum.

Estrutura de uma skin:

    minha-skin/
      skin.json
      idle.png
      thinking.png
      working-1.png
      working-2.png
      waiting.png
      done.png

E o skin.json:

    {
      "name": "A minha skin",
      "author": "alguem",
      "height": 96,
      "fps": 6,
      "bob": true,
      "shadow": true,
      "states": {
        "idle":     ["idle.png"],
        "thinking": ["thinking.png"],
        "working":  ["working-1.png", "working-2.png"],
        "waiting":  ["waiting.png"],
        "done":     ["done.png"]
      }
    }

Só o `states.idle` é obrigatório. Os estados que faltarem caem para o idle,
por isso uma skin de uma imagem só também funciona.
"""

import json
import os

from buddy_core import IDLE, THINKING, WORKING, WAITING, DONE, BUDDY_DIR

ESTADOS = [IDLE, THINKING, WORKING, WAITING, DONE]

# Onde procuramos skins, por ordem de prioridade
def pastas_de_skins(base_do_projeto):
    return [
        os.path.join(BUDDY_DIR, "skins"),          # ~/.clode/skins  (as do utilizador)
        os.path.join(base_do_projeto, "skins"),    # as que vêm no repositório
    ]


class Skin(object):
    """Uma skin já validada. Ainda não carregou imagem nenhuma."""

    def __init__(self, pasta, manifesto):
        self.pasta = pasta
        self.id = os.path.basename(pasta.rstrip(os.sep))
        self.nome = manifesto.get("name") or self.id
        self.autor = manifesto.get("author") or ""
        self.altura = int(manifesto.get("height") or 96)
        self.fps = max(1, min(24, int(manifesto.get("fps") or 6)))
        self.bob = bool(manifesto.get("bob", True))
        self.sombra = bool(manifesto.get("shadow", True))
        self.frames = {}   # estado -> lista de caminhos
        self._cache = {}   # estado -> lista de PhotoImage

        estados = manifesto.get("states") or {}
        for estado in ESTADOS:
            lista = estados.get(estado) or []
            if isinstance(lista, str):
                lista = [lista]
            caminhos = []
            for nome in lista:
                # nada de sair da pasta da skin
                nome = os.path.basename(str(nome))
                caminho = os.path.join(pasta, nome)
                if os.path.isfile(caminho):
                    caminhos.append(caminho)
            if caminhos:
                self.frames[estado] = caminhos

        if IDLE not in self.frames:
            raise ValueError("a skin '%s' não tem nenhuma imagem para o estado idle" % self.id)

        # os estados em falta reaproveitam o idle
        for estado in ESTADOS:
            self.frames.setdefault(estado, self.frames[IDLE])

    # ------------------------------------------------------------------
    def imagens(self, estado):
        """
        Devolve a lista de tk.PhotoImage do estado. Carrega à primeira vez e
        guarda, porque o Tkinter deita fora imagens sem referências vivas.
        """
        if estado in self._cache:
            return self._cache[estado]

        import tkinter as tk

        carregadas = []
        for caminho in self.frames.get(estado, []):
            try:
                img = tk.PhotoImage(file=caminho)
            except Exception:
                continue
            img = self._redimensionar(img)
            carregadas.append(img)

        if not carregadas and estado != IDLE:
            carregadas = self.imagens(IDLE)

        self._cache[estado] = carregadas
        return carregadas

    def _redimensionar(self, img):
        """
        Encolhe por números inteiros, que é tudo o que o Tk sabe fazer sozinho.
        Se a Pillow estiver instalada não passamos por aqui.
        """
        alvo = self.altura
        h = img.height()
        if h <= 0 or alvo <= 0:
            return img
        factor = int(round(float(h) / alvo))
        if factor > 1:
            return img.subsample(factor, factor)
        return img

    def __repr__(self):
        return "<Skin %s (%d estados)>" % (self.id, len(self.frames))


class SkinPillow(Skin):
    """Igual, mas com a Pillow a fazer o redimensionamento como deve ser."""

    def imagens(self, estado):
        if estado in self._cache:
            return self._cache[estado]

        try:
            from PIL import Image, ImageTk
        except Exception:
            return Skin.imagens(self, estado)

        carregadas = []
        for caminho in self.frames.get(estado, []):
            try:
                im = Image.open(caminho).convert("RGBA")
            except Exception:
                continue
            if im.height != self.altura:
                largura = max(1, int(im.width * (float(self.altura) / im.height)))
                im = im.resize((largura, self.altura), Image.LANCZOS)
            try:
                carregadas.append(ImageTk.PhotoImage(im))
            except Exception:
                # a Pillow existe mas nao consegue falar com este Tk
                return Skin.imagens(self, estado)

        if not carregadas and estado != IDLE:
            carregadas = self.imagens(IDLE)

        self._cache[estado] = carregadas
        return carregadas


def _tem_pillow():
    try:
        import PIL.ImageTk  # noqa: F401
        return True
    except Exception:
        return False


def carregar(pasta):
    """Carrega uma skin a partir da pasta. Devolve None se não der."""
    manifesto_path = os.path.join(pasta, "skin.json")
    if not os.path.isfile(manifesto_path):
        return None
    try:
        with open(manifesto_path, "r", encoding="utf-8") as f:
            manifesto = json.load(f)
        if not isinstance(manifesto, dict):
            return None
        classe = SkinPillow if _tem_pillow() else Skin
        return classe(pasta, manifesto)
    except Exception:
        return None


def descobrir(base_do_projeto):
    """
    Procura skins em todas as pastas conhecidas.
    Devolve um dict id -> Skin. As do utilizador ganham às do repositório.
    """
    encontradas = {}
    for raiz in reversed(pastas_de_skins(base_do_projeto)):
        if not os.path.isdir(raiz):
            continue
        for nome in sorted(os.listdir(raiz)):
            pasta = os.path.join(raiz, nome)
            if not os.path.isdir(pasta):
                continue
            skin = carregar(pasta)
            if skin:
                encontradas[skin.id] = skin
    return encontradas
