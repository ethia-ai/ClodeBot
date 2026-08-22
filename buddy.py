#!/usr/bin/env python3
"""
Clode: um bonequinho que fica suspenso no teu ecrã e te diz o que o
Claude Code anda a fazer em segundo plano.

    python3 buddy.py           # normal
    python3 buddy.py --demo    # simula uma sessão, para ver como fica

Arrastar com o botão esquerdo move o boneco. Botão direito abre o menu.
"""

import argparse
import math
import os
import platform
import random
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser

try:
    import tkinter as tk
except ImportError:
    sys.stderr.write(
        "O Tkinter não está instalado.\n"
        "  macOS  : já vem com o Python do python.org, ou 'brew install python-tk'\n"
        "  Ubuntu : sudo apt install python3-tk\n"
        "  Windows: reinstala o Python e marca a opção 'tcl/tk'\n"
    )
    sys.exit(1)

from buddy_core import (
    IDLE, THINKING, WORKING, WAITING, DONE, BACKGROUND, LOST, IDIOMAS,
    BuddyState, EventTail, EVENTS_FILE, BUDDY_DIR, formatar_duracao,
)

import json

import skins as skins_mod

BASE = os.path.dirname(os.path.abspath(__file__))
CONFIG_FILE = os.path.join(BUDDY_DIR, "config.json")
PID_FILE = os.path.join(BUDDY_DIR, "buddy.pid")


def ler_config():
    try:
        with open(CONFIG_FILE, "r", encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def gravar_config(d):
    try:
        os.makedirs(BUDDY_DIR, exist_ok=True)
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(d, f)
    except Exception:
        pass


def _pid_vivo(pid):
    try:
        os.kill(pid, 0)
        return True
    except Exception:
        return False


def reivindicar_bloqueio():
    """Confirma que nao ha outro Clode vivo e regista o nosso pid. Devolve
    False se ja houver outra instancia a correr (a chamadora deve sair
    logo, antes de abrir janela nenhuma). Protege contra dois hooks do
    Claude Code a arrancarem o Clode quase ao mesmo tempo."""
    try:
        with open(PID_FILE, "r", encoding="utf-8") as f:
            pid_existente = int(f.read().strip())
        if pid_existente != os.getpid() and _pid_vivo(pid_existente):
            return False
    except Exception:
        pass
    try:
        os.makedirs(BUDDY_DIR, exist_ok=True)
        with open(PID_FILE, "w", encoding="utf-8") as f:
            f.write(str(os.getpid()))
    except Exception:
        pass
    return True


def libertar_bloqueio():
    """So apaga o ficheiro de bloqueio se ainda for o nosso; nunca o de
    uma instancia mais nova que possa ja ter reivindicado o lugar."""
    try:
        with open(PID_FILE, "r", encoding="utf-8") as f:
            pid_no_ficheiro = int(f.read().strip())
        if pid_no_ficheiro == os.getpid():
            os.remove(PID_FILE)
    except Exception:
        pass

SISTEMA = platform.system()
CHAVE_TRANSPARENTE = "#ff00ff"

# Link de apoio ao autor do projecto. Deixa em branco ("") para tirar
# a opção do menu, e o lembrete que lhe está associado, por completo.
LINK_APOIO = "https://buymeacoffee.com/ethia"

# Ao fim de quantas tarefas terminadas mostramos a primeira vez, e de
# quantas em quantas se repete depois disso, um lembrete discreto no
# balão a apontar para o link de apoio. Primeira vez em APOIO_PRIMEIRO,
# depois em APOIO_PRIMEIRO + APOIO_REPETICAO, + 2*APOIO_REPETICAO, etc.
# APOIO_PRIMEIRO 0 ou menos desliga isto por completo.
APOIO_PRIMEIRO = 25
APOIO_REPETICAO = 50

# Versao actual, e onde procurar por uma mais recente ("Check for
# updates" no menu). Muda REPO_GITHUB para o teu "utilizador/repo" antes
# de publicares o teu fork, senao a verificacao nunca encontra nada.
VERSAO = "1.0.0"
REPO_GITHUB = "ethia-ai/ClodeBot"

LARGURA, ALTURA = 300, 266
CHAO = 200          # onde assentam os pés do boneco
CENTRO = LARGURA // 2

CORES = {
    IDLE:       {"corpo": "#8a8f98", "aura": "#6b6f76"},
    # violeta: distingue-se a olho de todos os outros estados, e liberta
    # o azul para ser exclusivo do BACKGROUND (ver nota abaixo)
    THINKING:   {"corpo": "#9b6dd6", "aura": "#7a4fb0"},
    WORKING:    {"corpo": "#ef7f2c", "aura": "#c4611b"},
    WAITING:    {"corpo": "#e0403a", "aura": "#b32e29"},
    DONE:       {"corpo": "#4caf68", "aura": "#3a8a51"},
    # azul reservado so para isto: tarefa a decorrer sem visibilidade.
    # Nenhum outro estado usa azul, para nao haver confusao a olho.
    BACKGROUND: {"corpo": "#3b9ae1", "aura": "#2472ad"},
    # a sessao morreu a meio: o unico estado que quer mesmo a tua atencao
    LOST:       {"corpo": "#e8622c", "aura": "#b8461a"},
}
TEXTO = "#ffffff"

# Aparência do boneco Classic (desenhado a formas): corpo branco, "ecrã"
# escuro na cara com o brilho do estado, chevron no peito, igual ao
# ClodeBot na silhueta, mas sem depender de nenhuma imagem.
CLASSIC_CORPO = "#f2f1ec"
CLASSIC_CONTORNO = "#2b2a27"
CLASSIC_ECRA = "#1c2430"
CLASSIC_BRACO = CLASSIC_CORPO  # brancos, iguais ao corpo, sem o bug antigo do braço pontilhado
# Espessura do contorno escuro dos bracos, de cada lado. O corpo tem
# contorno de 2 via outline= do create_oval; os bracos sao linhas e nao
# tem essa opcao, por isso o contorno e desenhado a mao (ver
# _desenhar_corpo). 2 iguala a espessura do resto da silhueta.
BRACO_CONTORNO = 2

# Multiplicadores da velocidade a que o boneco flutua (sobe e desce).
# 1.0 e a velocidade original; ajustavel no menu, gravado entre sessoes.
VELOCIDADE_NIVEIS = {"slow": 0.6, "normal": 1.0, "fast": 1.8}
VELOCIDADE_NOMES = {"slow": "Slow", "normal": "Normal", "fast": "Fast"}
BALAO_FUNDO = "#faf9f5"
BALAO_BORDA = "#d8d3c8"
BALAO_TEXTO = "#2b2a27"

# O Tk no macOS (8.6.13+ e o 9.x) tem uma regressao conhecida: sobre uma
# janela totalmente transparente ("-transparent" + bg "systemTransparent"),
# formas vectoriais desenham-se bem mas imagens bitmap nao aparecem. Em vez
# de depender dessa transparencia (que pode desaparecer ou voltar consoante
# a versao do Tk de cada pessoa), o Clode desenha-se sempre dentro de um
# pequeno cartao opaco. Continua a flutuar por cima de tudo e a arrastar-se
# na mesma, so deixa de "recortar" o fundo do ecra.
CARTAO_FUNDO = "#211f1b"
CARTAO_BORDA = "#3a372d"

# Balao com o nome da pasta e da sessao, por baixo do boneco, estilo
# terminal: fundo escuro com texto monoespaçado. A linha da PASTA e
# sempre neutra de proposito — e contexto, nao estado. Se fosse verde,
# leria-se como "concluido" e entraria em conflito com o boneco, que ja
# usa o verde para isso. Quem acompanha o estado e so a linha da SESSAO,
# que assume a cor do estado actual.
PROJETO_FUNDO = "#0a0d0a"
PROJETO_BORDA = "#2f2d28"
PROJETO_TEXTO = "#c9c6bd"

# O Helvetica nao tem glifos chineses, japoneses nem coreanos. Para essas
# linguas tentamos familias tipicas de cada sistema, pela ordem, e ficamos
# com a primeira que exista mesmo.
FAMILIAS = {
    "zh": ["PingFang SC", "Hiragino Sans GB", "Microsoft YaHei",
           "Noto Sans CJK SC", "Source Han Sans SC", "SimHei"],
    "ja": ["Hiragino Sans", "Hiragino Kaku Gothic ProN", "Yu Gothic",
           "Meiryo", "Noto Sans CJK JP", "Source Han Sans JP"],
    "ko": ["Apple SD Gothic Neo", "Malgun Gothic", "Noto Sans CJK KR",
           "Source Han Sans KR", "NanumGothic"],
}
FAMILIAS_BASE = ["Helvetica Neue", "Helvetica", "Segoe UI", "DejaVu Sans", "Arial"]

# Algumas instalacoes de Python no macOS (tipicamente a de fabrica, nunca
# actualizada) trazem um Tcl/Tk tao antigo que ABORTA o processo por
# completo ao pedir transparencia total de janela ("macOS 15 (1507) or
# later required..."). Isto nao e uma excepcao Python normal, e um abort
# ao nivel do sistema: nenhum try/except dentro deste programa o consegue
# apanhar. A unica forma segura de nao rebentar com isto e testar antes,
# num processo a parte e descartavel, e nunca tentar a transparencia real
# se esse teste falhar.
_TESTE_TRANSPARENCIA = '''
import tkinter as tk
r = tk.Tk()
r.wm_attributes("-transparent", True)
r.config(bg="systemTransparent")
r.update_idletasks()
print("OK")
'''


def testar_transparencia():
    """Tenta a transparencia total num processo descartavel. Devolve True
    se for segura, False caso contrario (incluindo timeout ou abort)."""
    if SISTEMA != "Darwin":
        return True
    try:
        r = subprocess.run(
            [sys.executable, "-c", _TESTE_TRANSPARENCIA],
            capture_output=True, timeout=5, text=True,
        )
        return r.returncode == 0 and "OK" in r.stdout
    except Exception:
        return False


def escolher_fonte(idioma):
    """Devolve a primeira familia instalada que serve para este idioma."""
    try:
        import tkinter.font as tkfont
        disponiveis = {f.lower() for f in tkfont.families()}
    except Exception:
        disponiveis = set()
    for f in FAMILIAS.get(idioma, []) + FAMILIAS_BASE:
        if f.lower() in disponiveis:
            return f
    return "TkDefaultFont"


FAMILIAS_MONO = ["Menlo", "Consolas", "DejaVu Sans Mono", "Courier New", "Monaco"]


def escolher_fonte_mono():
    """Fonte monoespaçada para o balão do projecto, estilo terminal."""
    try:
        import tkinter.font as tkfont
        disponiveis = {f.lower() for f in tkfont.families()}
    except Exception:
        disponiveis = set()
    for f in FAMILIAS_MONO:
        if f.lower() in disponiveis:
            return f
    return "TkFixedFont"


def poligono_redondo(canvas, x1, y1, x2, y2, r=14, **kw):
    """Rectângulo de cantos redondos desenhado como polígono suavizado."""
    pts = [
        x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r,
        x2, y2 - r, x2, y2, x2 - r, y2, x1 + r, y2,
        x1, y2, x1, y2 - r, x1, y1 + r, x1, y1,
    ]
    return canvas.create_polygon(pts, smooth=True, **kw)


class Clode:
    def __init__(self, root, demo=False, idioma="en", skin=None):
        self.root = root
        self.demo = demo
        self.config = ler_config()
        self.idioma = idioma
        self.skins = skins_mod.descobrir(BASE)
        escolhida = skin if skin is not None else self.config.get("skin")
        if escolhida and escolhida not in self.skins:
            # pedida uma skin que ja nao existe (por exemplo, guardada de
            # uma versao antiga que foi renomeada ou removida): esquece-a
            escolhida = None
        # por omissao usa o boneco desenhado a codigo (parece-se com o
        # ClodeBot mas e so formas, por isso e sempre transparente a
        # serio, sem o bug de imagens do Tk no macOS descrito acima de
        # CARTAO_FUNDO). A imagem PNG do ClodeBot fica disponivel no menu
        # para quem preferir a arte tal como foi gerada, sabendo que isso
        # implica o cartao opaco em vez do recorte transparente.
        self.skin = self.skins.get(escolhida) if escolhida else None
        self.estado = BuddyState(idioma=idioma)
        # o histórico de durações sobrevive entre arranques, é o que
        # permite dar um palpite de quanto falta
        hist = self.config.get("historico")
        if isinstance(hist, list):
            self.estado.historico_tarefas = [float(x) for x in hist if isinstance(x, (int, float))][-30:]
        self.tarefas_concluidas = int(self.config.get("tarefas_concluidas", 0))
        self.apoio_proximo = int(self.config.get("apoio_proximo", APOIO_PRIMEIRO))
        # Ao arrancar, relê as ultimas 2 horas de eventos para reconstruir
        # o estado. Sem isto, fechar e reabrir o ClodeBot fazia-o esquecer
        # que havia uma tarefa em segundo plano a decorrer, e ficava
        # cinzento como se nada se passasse.
        self.tail = EventTail(EVENTS_FILE, recuperar_desde=2 * 3600)
        self._a_recuperar = not demo

        self.frase = self.estado.txt["ola"]
        self.frase_ate = time.time() + 6
        self.estado_anterior = IDLE
        self.balao_visivel = True
        self.projeto_visivel = bool(self.config.get("projeto_visivel", True))
        self.velocidade_nivel = self.config.get("velocidade", "normal")
        if self.velocidade_nivel not in VELOCIDADE_NIVEIS:
            self.velocidade_nivel = "normal"
        self.sempre_no_topo = bool(self.config.get("sempre_no_topo", True))
        self.autostart_ativo = bool(self.config.get("autostart", True))
        self.sessao_fixada = None
        self.sessao_fixada_ate = 0
        self.balao_e_apoio = False  # este balao especifico e o lembrete do cafe?
        self.balao_bbox = None  # area clicavel do balao actual, em pixeis
        self._cursor_actual = None
        self._dx, self._dy = 0, 0
        self.frame = 0
        self.blink_em = time.time() + random.uniform(2, 6)
        self.blink_ate = 0

        self._cartao_id = None
        self._modo_transparente = False
        self._transparencia_ok = self.config.get("transparencia_ok")
        if self._transparencia_ok is None:
            self._transparencia_ok = testar_transparencia()
            self.config["transparencia_ok"] = self._transparencia_ok
            gravar_config(self.config)
        self._montar_janela()
        self._aplicar_visual()
        self.fonte = (escolher_fonte(idioma), 12)
        self.fonte_projeto = (escolher_fonte_mono(), 10)
        self._montar_canvas()
        self._montar_label_skin()
        self._aplicar_visual()
        self._ligar_eventos()

        if demo:
            self._guiao = self._guiao_demo()
            self._demo_proximo = time.time() + 1.5

        self.loop()

    # ------------------------------------------------------------------
    def _montar_janela(self):
        r = self.root
        r.title("Clode")
        r.overrideredirect(True)
        r.wm_attributes("-topmost", self.sempre_no_topo)

        ecra_w = r.winfo_screenwidth()
        ecra_h = r.winfo_screenheight()
        pos = self.config.get("pos")
        if isinstance(pos, list) and len(pos) == 2:
            x, y = int(pos[0]), int(pos[1])
            x = max(0, min(x, ecra_w - 60))
            y = max(0, min(y, ecra_h - 60))
        else:
            x = ecra_w - LARGURA - 40
            y = ecra_h - ALTURA - 100
        r.geometry("%dx%d+%d+%d" % (LARGURA, ALTURA, x, y))

    def _aplicar_visual(self):
        """Decide entre transparencia total (o ClodeBot nativo, feito so de
        formas, nunca teve o bug de imagens do Tk) e um cartao opaco
        (qualquer skin de imagem que a pessoa venha a adicionar propria,
        ver SKINS.md, que no macOS esbarra no bug descrito em CARTAO_FUNDO).
        Tambem cai no cartao, mesmo sem nenhuma imagem, quando o teste de
        transparencia (ver testar_transparencia) falhou: nesses Macs com
        Tcl/Tk desactualizado, so PEDIR transparencia total a janela ja
        aborta o processo, seja o que for que se desenhe depois disso.
        So o macOS alterna; no Windows a chave de cor sempre funcionou
        para os dois casos; no Linux fica-se pelo cartao, por seguranca,
        ja que a maioria dos gestores de janelas nao suporta bem
        transparencia por chave de cor.
        Chamado no arranque e sempre que a skin muda."""
        r = self.root
        raster = self.skin is not None

        if SISTEMA == "Darwin" and not raster and self._transparencia_ok:
            try:
                r.wm_attributes("-transparent", True)
            except tk.TclError:
                pass
            try:
                r.wm_attributes("-alpha", 1.0)
            except tk.TclError:
                pass
            self.fundo = "systemTransparent"
            self._modo_transparente = True
        elif SISTEMA == "Windows":
            r.wm_attributes("-transparentcolor", CHAVE_TRANSPARENTE)
            self.fundo = CHAVE_TRANSPARENTE
            self._modo_transparente = True
        else:
            if SISTEMA == "Darwin":
                try:
                    r.wm_attributes("-transparent", False)
                except tk.TclError:
                    pass
            try:
                r.wm_attributes("-alpha", 0.96)
            except tk.TclError:
                pass
            self.fundo = CARTAO_FUNDO
            self._modo_transparente = False

        r.config(bg=self.fundo)
        if hasattr(self, "canvas"):
            self.canvas.config(bg=self.fundo)
        if hasattr(self, "label_skin"):
            self.label_skin.config(bg=self.fundo)

        # o cartao so existe em modo opaco
        if hasattr(self, "canvas"):
            if self._modo_transparente and self._cartao_id is not None:
                self.canvas.delete(self._cartao_id)
                self._cartao_id = None
            elif not self._modo_transparente and self._cartao_id is None:
                self._cartao_id = self._desenhar_cartao(self.canvas)

    def _montar_canvas(self):
        self.canvas = tk.Canvas(
            self.root, width=LARGURA, height=ALTURA,
            bg=self.fundo, highlightthickness=0, bd=0,
        )
        self.canvas.pack()

    def _montar_label_skin(self):
        # O canvas.create_image nao compoe bem sobre uma janela totalmente
        # transparente em alguns Tk do macOS: as formas desenhadas (ovais,
        # texto) aparecem, mas a imagem fica invisivel. Um Label normal, por
        # cima do canvas, nao tem esse problema. Fica escondido ate haver
        # uma skin activa.
        self.label_skin = tk.Label(
            self.root, bd=0, highlightthickness=0,
            bg=self.fundo,
        )
        self._img_actual = None  # guarda referencia viva, o Tk nao a guarda sozinho

    def _ligar_eventos(self):
        c = self.canvas
        c.bind("<Button-1>", self._agarrar)
        c.bind("<B1-Motion>", self._arrastar)
        c.bind("<Double-Button-1>", lambda e: self._nova_frase(forcar=True))
        botao_direito = "<Button-2>" if SISTEMA == "Darwin" else "<Button-3>"
        c.bind(botao_direito, self._menu)
        self.root.bind("<Escape>", lambda e: self.sair())
        self.root.protocol("WM_DELETE_WINDOW", self.sair)

    def sair(self):
        self.config.update({
            "pos": [self.root.winfo_x(), self.root.winfo_y()],
            "historico": self.estado.historico_tarefas[-30:],
            "balao": self.balao_visivel,
            "lang": self.idioma,
            "skin": self.skin.id if self.skin else None,
            "tarefas_concluidas": self.tarefas_concluidas,
            "apoio_proximo": self.apoio_proximo,
            "sempre_no_topo": self.sempre_no_topo,
            "projeto_visivel": self.projeto_visivel,
            "velocidade": self.velocidade_nivel,
            "autostart": self.autostart_ativo,
        })
        gravar_config(self.config)
        libertar_bloqueio()
        self.root.destroy()

    # ------------------------------------------------------------------
    def _agarrar(self, e):
        if self.balao_e_apoio and self.balao_visivel and self._dentro_do_balao(e.x, e.y):
            if LINK_APOIO:
                webbrowser.open(LINK_APOIO)
            return
        self._dx, self._dy = e.x, e.y

    def _dentro_do_balao(self, x, y):
        if not self.balao_bbox:
            return False
        bx1, by1, bx2, by2 = self.balao_bbox
        return bx1 <= x <= bx2 and by1 <= y <= by2

    def _arrastar(self, e):
        x = self.root.winfo_pointerx() - self._dx
        y = self.root.winfo_pointery() - self._dy
        self.root.geometry("+%d+%d" % (x, y))

    def _menu(self, e):
        m = tk.Menu(self.root, tearoff=0)
        m.add_command(
            label="Hide think bubble" if self.balao_visivel else "Show think bubble",
            command=self._alternar_balao,
        )
        m.add_command(
            label="Hide project bar" if self.projeto_visivel else "Show project bar",
            command=self._alternar_projeto,
        )
        if self.estado.background_pendente:
            m.add_command(label="Mark background task as done",
                          command=self._limpar_background)
        if len(self.estado.sessoes) > 1:
            m.add_command(label="View another session",
                          command=self._ver_outra_sessao)
        linguas = tk.Menu(m, tearoff=0)
        for codigo, pacote in IDIOMAS.items():
            etiqueta = ("* " if codigo == self.idioma else "   ") + pacote["nome"]
            linguas.add_command(label=etiqueta,
                                command=lambda c=codigo: self._trocar_idioma(c))
        m.add_cascade(label="Language", menu=linguas)

        velocidades = tk.Menu(m, tearoff=0)
        for codigo, nome in VELOCIDADE_NOMES.items():
            etiqueta = ("* " if codigo == self.velocidade_nivel else "   ") + nome
            velocidades.add_command(label=etiqueta,
                                    command=lambda c=codigo: self._trocar_velocidade(c))
        m.add_cascade(label="Speed", menu=velocidades)

        if self.skins:
            peles = tk.Menu(m, tearoff=0)
            marca_v = "* " if self.skin is None else "   "
            peles.add_command(label=marca_v + "ClodeBot (native)",
                              command=lambda: self._trocar_skin(None))
            for sid in sorted(self.skins):
                marca = "* " if self.skin and self.skin.id == sid else "   "
                peles.add_command(label=marca + self.skins[sid].nome,
                                  command=lambda i=sid: self._trocar_skin(i))
            m.add_cascade(label="Character", menu=peles)
        m.add_separator()
        m.add_command(label="Snap to corner", command=self._encaixar_canto)
        m.add_command(
            label="Turn off always on top" if self.sempre_no_topo
            else "Turn on always on top",
            command=self._alternar_topo,
        )
        m.add_command(label="Reset time estimate",
                      command=self._resetar_historico)
        m.add_command(label="Check for updates",
                      command=self._verificar_atualizacoes)
        m.add_separator()
        if LINK_APOIO:
            m.add_command(label="☕ Support ClodeBot's creator",
                          command=lambda: webbrowser.open(LINK_APOIO))
            m.add_separator()
        m.add_command(
            label="Turn off ClodeBot" if self.autostart_ativo
            else "Turn on auto-start with Claude Code",
            command=self._alternar_autostart,
        )
        m.add_command(label="Quit", command=self.sair)
        try:
            m.tk_popup(e.x_root, e.y_root)
        finally:
            # Se a opcao escolhida fechou a janela (Quit, Turn off), o
            # widget do menu ja nao existe e o grab_release rebenta. Nao
            # ha nada a libertar nesse caso.
            try:
                m.grab_release()
            except tk.TclError:
                pass

    def _trocar_skin(self, sid):
        self.skin = self.skins.get(sid) if sid else None
        self._aplicar_visual()

    def _encaixar_canto(self):
        """Volta a por o boneco no canto de origem, tal como aparece na
        primeira vez que o programa corre."""
        ecra_w = self.root.winfo_screenwidth()
        ecra_h = self.root.winfo_screenheight()
        x = ecra_w - LARGURA - 40
        y = ecra_h - ALTURA - 100
        self.root.geometry("+%d+%d" % (x, y))

    def _alternar_topo(self):
        self.sempre_no_topo = not self.sempre_no_topo
        try:
            self.root.wm_attributes("-topmost", self.sempre_no_topo)
        except tk.TclError:
            pass

    def _alternar_autostart(self):
        """'Turn off ClodeBot' desliga o arranque automatico (o Claude
        Code deixa de o voltar a abrir sozinho) e fecha ja esta janela.
        'Turn on' so liga a preferencia outra vez, sem fechar nada, ja
        que so aparece quando alguem correu o programa a mao com o
        arranque automatico desligado."""
        self.autostart_ativo = not self.autostart_ativo
        self.config["autostart"] = self.autostart_ativo
        gravar_config(self.config)
        if not self.autostart_ativo:
            self.sair()

    def _resetar_historico(self):
        """Apaga a memoria de duracoes passadas, usada so para o palpite
        de 'quanto falta'. Nao mexe em mais nada."""
        self.estado.historico_tarefas = []
        self.estado.duracao_ultima_tarefa = None

    def _ver_outra_sessao(self):
        """Avanca para a proxima sessao conhecida e fixa o balao do
        projecto nela por uns segundos. Mostra o retrato mais recente
        dessa sessao (pode nao ser o que esta a acontecer agora mesmo,
        se ela estiver parada ha um bocado)."""
        ids = list(self.estado.sessoes.keys())
        if not ids:
            return
        actual = self.sessao_fixada or self.estado.sessao_actual
        if actual in ids:
            proxima = ids[(ids.index(actual) + 1) % len(ids)]
        else:
            proxima = ids[0]
        self.sessao_fixada = proxima
        self.sessao_fixada_ate = time.time() + 10
        self.balao_visivel = True

    def _verificar_atualizacoes(self):
        """Pergunta ao GitHub se ha uma versao mais recente, sem bloquear
        a janela: a rede corre numa thread a parte, o resultado volta ao
        balao atraves de root.after (a unica forma segura de mexer no Tk
        a partir de outra thread)."""
        self.frase = "Checking for updates..."
        self.frase_ate = time.time() + 30
        self.balao_visivel = True
        threading.Thread(target=self._verificar_atualizacoes_bg, daemon=True).start()

    def _verificar_atualizacoes_bg(self):
        url = "https://api.github.com/repos/%s/releases/latest" % REPO_GITHUB
        resultado = None
        try:
            req = urllib.request.Request(url, headers={"Accept": "application/vnd.github+json"})
            with urllib.request.urlopen(req, timeout=6) as resp:
                dados = json.loads(resp.read().decode("utf-8"))
            tag = str(dados.get("tag_name") or "").lstrip("v")
            link = dados.get("html_url") or ("https://github.com/%s/releases" % REPO_GITHUB)
            if tag and tag != VERSAO:
                resultado = ("update", tag, link)
            else:
                resultado = ("uptodate", VERSAO, None)
        except Exception:
            resultado = ("erro", None, None)
        self.root.after(0, lambda: self._mostrar_resultado_update(resultado))

    def _mostrar_resultado_update(self, resultado):
        tipo, valor, link = resultado
        if tipo == "update":
            self.frase = "v%s is out (you have v%s) — opening the release page." % (valor, VERSAO)
            webbrowser.open(link)
        elif tipo == "uptodate":
            self.frase = "You're on the latest version (v%s)." % valor
        else:
            self.frase = "Couldn't check for updates right now."
        self.frase_ate = time.time() + 8
        self.balao_visivel = True

    def _trocar_idioma(self, codigo):
        """Troca a língua sem perder o estado nem o histórico."""
        if codigo == self.idioma or codigo not in IDIOMAS:
            return
        self.idioma = codigo
        self.estado.txt = IDIOMAS[codigo]
        self.fonte = (escolher_fonte(codigo), 12)
        self._nova_frase(forcar=True)

    def _trocar_velocidade(self, codigo):
        if codigo not in VELOCIDADE_NIVEIS:
            return
        self.velocidade_nivel = codigo

    def _alternar_balao(self):
        self.balao_visivel = not self.balao_visivel

    def _alternar_projeto(self):
        self.projeto_visivel = not self.projeto_visivel

    def _limpar_background(self):
        self.estado.limpar_background()
        self._nova_frase(forcar=True)

    # ------------------------------------------------------------------
    def _guiao_demo(self):
        """Sequência de eventos falsos, para ver o boneco sem o Claude Code."""
        pasta = "Clode Demo"
        return [
            (0.0, {"event": "UserPromptSubmit", "cwd": pasta, "session": "demo1111",
                   "prompt": "Cria um bot flutuante para o Claude Code"}),
            (2.0, {"event": "PreToolUse", "tool": "Read", "cwd": pasta, "session": "demo1111"}),
            (4.5, {"event": "PostToolUse", "cwd": pasta, "session": "demo1111"}),
            (5.5, {"event": "PreToolUse", "tool": "Grep", "cwd": pasta, "session": "demo1111"}),
            (8.0, {"event": "PostToolUse", "cwd": pasta, "session": "demo1111"}),
            (9.0, {"event": "PreToolUse", "tool": "Bash", "cwd": pasta, "session": "demo1111"}),
            (16.0, {"event": "PostToolUse", "cwd": pasta, "session": "demo1111"}),
            (17.0, {"event": "Notification", "msg": "Posso correr este comando?",
                    "cwd": pasta, "session": "demo1111"}),
            (23.0, {"event": "PreToolUse", "tool": "Edit", "cwd": pasta, "session": "demo1111"}),
            (27.0, {"event": "PostToolUse", "cwd": pasta, "session": "demo1111"}),
            (29.0, {"event": "Stop", "cwd": pasta, "session": "demo1111"}),
        ]

    def _puxar_demo(self, agora):
        if not self._guiao or agora < self._demo_proximo:
            return []
        base = self._demo_proximo
        saida = []
        while self._guiao and base + self._guiao[0][0] <= agora:
            _, ev = self._guiao.pop(0)
            ev = dict(ev, ts=agora)
            saida.append(ev)
        if not self._guiao:
            self._guiao = self._guiao_demo()
            self._demo_proximo = agora + 8
        return saida

    # ------------------------------------------------------------------
    def _deve_pedir_apoio(self):
        return (
            LINK_APOIO
            and APOIO_PRIMEIRO > 0
            and self.tarefas_concluidas >= self.apoio_proximo
        )

    def _frase_apoio(self):
        textos = {
            "en": "\u2615 We've worked hard together! Consider supporting ClodeBot with a $2 coffee.",
            "pt": "\u2615 Trabalh\u00e1mos muito juntos! Considera apoiar o ClodeBot com um caf\u00e9 de $2.",
            "es": "\u2615 \u00a1Hemos trabajado mucho juntos! Considera apoyar a ClodeBot con un caf\u00e9 de 2$.",
            "fr": "\u2615 On a beaucoup travaill\u00e9 ensemble\u00a0! Pense \u00e0 soutenir ClodeBot avec un caf\u00e9 \u00e0 2$.",
            "de": "\u2615 Wir haben viel zusammen geschafft! Unterst\u00fctz ClodeBot doch mit einem Kaffee f\u00fcr 2$.",
            "it": "\u2615 Abbiamo lavorato tanto insieme! Considera di sostenere ClodeBot con un caff\u00e8 da 2$.",
            "zh": "\u2615 \u6211\u4eec\u4e00\u8d77\u5b8c\u6210\u4e86\u5f88\u591a\u5de5\u4f5c\uff01\u8003\u8651\u7528\u4e00\u676f 2 \u7f8e\u5143\u7684\u5496\u5561\u652f\u6301 ClodeBot \u5427\u3002",
            "ja": "\u2615 \u305f\u304f\u3055\u3093\u4e00\u7dd2\u306b\u9811\u5f35\u3063\u305f\u306d\uff01\uff12\u30c9\u30eb\u306e\u30b3\u30fc\u30d2\u30fc\u3067 ClodeBot \u3092\u5fdc\u63f4\u3057\u3066\u307f\u306a\u3044\uff1f",
            "ko": "\u2615 \uc6b0\ub9ac \uc815\ub9d0 \ub9ce\uc774 \ud568\uaed8 \uc77c\ud588\ub124\uc694! 2\ub2ec\ub7ec \ucee4\ud53c\ub85c ClodeBot\uc744 \uc751\uc6d0\ud574 \ubcf4\ub294 \uac74 \uc5b4\ub54c\uc694?",
        }
        return textos.get(self.idioma, textos["en"])

    def _nova_frase(self, forcar=False):
        agora = time.time()
        if self.estado.state == LOST and not forcar:
            # o alarme fica ate a situacao mudar; nao e substituido por
            # frases de rotina
            return
        if self.estado.state == BACKGROUND:
            # contador ao vivo: refresca de segundo a segundo para o
            # tempo decorrido correr a vista
            if forcar or agora >= self.frase_ate:
                self.frase = self.estado.falar(agora)
                self.frase_ate = agora + 1
                self.balao_e_apoio = False
            return
        if forcar or agora >= self.frase_ate:
            self.frase = self.estado.falar(agora)
            self.frase_ate = agora + (4 if self.estado.state == WORKING else 7)
            self.balao_e_apoio = False

    def loop(self):
        agora = time.time()
        self.frame += 1

        eventos = self._puxar_demo(agora) if self.demo else self.tail.novas()

        if self._a_recuperar and eventos:
            # Primeira leitura depois de arrancar: estes eventos sao
            # historico, nao coisas que acabaram de acontecer. Reconstroi
            # o estado em silencio — sem contar tarefas para o lembrete do
            # cafe, e sem reagir a cada passo como se fosse novo.
            for ev in eventos:
                self.estado.encaixar(ev, now=ev.get("ts", agora))
            self._a_recuperar = False
            self._nova_frase(forcar=True)
            eventos = []

        for ev in eventos:
            anterior = self.estado.state
            self.estado.encaixar(ev, now=agora)
            if self.estado.state != anterior:
                # muda de estado, fala já
                if self.estado.state == WAITING and ev.get("msg"):
                    self.frase = ev["msg"]
                    self.frase_ate = agora + 12
                    self.balao_e_apoio = False
                elif self.estado.state == DONE:
                    self.tarefas_concluidas += 1
                    if self._deve_pedir_apoio():
                        self.apoio_proximo += APOIO_REPETICAO
                        self.frase = self._frase_apoio()
                        self.frase_ate = agora + 10
                        self.balao_e_apoio = True
                    else:
                        self._nova_frase(forcar=True)
                elif self.estado.state == LOST:
                    # alarme: forca o balao a aparecer mesmo que a pessoa
                    # o tenha escondido, e mantem a mensagem muito mais
                    # tempo que uma frase normal — e o unico caso em que
                    # o ClodeBot insiste em ser visto
                    self.balao_visivel = True
                    self.balao_e_apoio = False
                    self.frase = self.estado.falar(agora)
                    self.frase_ate = agora + 120
                else:
                    self._nova_frase(forcar=True)
                self.balao_visivel = True
        # O tick pode mudar o estado sozinho, sem evento nenhum (por
        # exemplo, DONE a voltar para IDLE). Nesse caso a frase tambem
        # tem de ser refeita, senao ficava a dizer uma coisa enquanto o
        # boneco ja mostrava outra.
        antes_do_tick = self.estado.state
        self.estado.tick(agora)
        if self.estado.state != antes_do_tick:
            self._nova_frase(forcar=True)
        else:
            self._nova_frase()

        # pestanejar
        if agora >= self.blink_em:
            self.blink_ate = agora + 0.14
            self.blink_em = agora + random.uniform(2.5, 7)

        self._desenhar(agora)
        self.root.after(70, self.loop)

    # ------------------------------------------------------------------
    def _desenhar(self, agora):
        c = self.canvas
        for item in c.find_all():
            if item != self._cartao_id:
                c.delete(item)
        st = self.estado.state
        cor = CORES.get(st, CORES[IDLE])

        # o boneco flutua ao de leve; quando trabalha, mexe-se mais
        if st == LOST:
            # parado: reforca visualmente que isto nao esta a andar
            amplitude, velocidade_base = 0, 1.0
        elif st == BACKGROUND:
            # movimento suave e continuo: esta vivo, so nao se ve o que faz
            amplitude, velocidade_base = 4, 1.2
        else:
            amplitude = 6 if st in (WORKING, THINKING) else 3
            velocidade_base = 3.2 if st == WORKING else 1.6
        velocidade = velocidade_base * VELOCIDADE_NIVEIS[self.velocidade_nivel]
        bob = math.sin(agora * velocidade) * amplitude

        if self.skin:
            if not self.skin.bob:
                bob = 0
            topo = self._desenhar_skin(c, st, agora, bob)
        else:
            self.label_skin.place_forget()
            cy = CHAO - 34 + bob
            self._desenhar_sombra(c, bob)
            self._desenhar_corpo(c, CENTRO, cy, cor, st, agora)
            topo = cy - 52

        if self.balao_visivel:
            self._desenhar_balao(c, topo)
        else:
            self.balao_e_apoio = False
            self._atualizar_cursor()
        if self.projeto_visivel:
            self._desenhar_projeto(c, cor)

    def _desenhar_skin(self, c, st, agora, bob):
        """Posiciona o Label da skin e devolve o topo, para o balao se encostar."""
        quadros = self.skin.imagens(st)
        if not quadros:
            self.label_skin.place_forget()
            return CHAO - 90
        img = quadros[int(agora * self.skin.fps) % len(quadros)]
        altura = img.height()
        largura = img.width()
        base = CHAO + 8 + bob
        if self.skin.sombra:
            self._desenhar_sombra(c, bob)
        if img is not self._img_actual:
            # so troca a imagem do Label quando ela muda mesmo (poucas
            # vezes por segundo); poupa trabalho ao gestor de geometria
            self._img_actual = img
            self.label_skin.configure(image=img)
        # anchor "s": x,y é o centro da base da imagem
        self.label_skin.place(
            x=CENTRO - largura // 2, y=base - altura,
            width=largura, height=altura,
        )
        self.label_skin.lift()
        return base - altura - 6

    def _desenhar_cartao(self, c):
        """Fundo opaco de cantos arredondados atras de tudo o resto.
        Desenhado uma unica vez (nunca muda), nao entra no ciclo por frame."""
        return poligono_redondo(
            c, 2, 2, LARGURA - 2, ALTURA - 2, r=22,
            fill=CARTAO_FUNDO, outline=CARTAO_BORDA, width=1,
        )

    def _desenhar_sombra(self, c, bob):
        largura = 46 - bob * 0.8
        c.create_oval(
            CENTRO - largura, CHAO + 4, CENTRO + largura, CHAO + 16,
            fill="#000000", outline="", stipple="gray25",
        )

    def _desenhar_projeto(self, c, cor):
        """Mostrador estilo terminal por baixo do boneco: a pasta do
        projecto em cima (verde, sempre a mesma cor), e por baixo, quando
        ja existe, a etiqueta da sessao, na cor do estado dela — para se
        perceber a que sessao pertence este balao, mesmo saltando entre
        varias. Normalmente mostra a sessao mais recente a falar; depois
        de "View another session" no menu, mostra por uns segundos o
        retrato mais recente de outra sessao conhecida, marcado como tal.
        So aparece depois de chegar o primeiro evento com uma pasta; antes
        disso nao ha nada a mostrar."""
        agora = time.time()
        a_ver_outra = False
        if self.sessao_fixada:
            if agora < self.sessao_fixada_ate and self.sessao_fixada in self.estado.sessoes:
                info = self.estado.sessoes[self.sessao_fixada]
                nome = info.get("projeto")
                etiqueta = info.get("label")
                cor = CORES.get(info.get("state"), cor)
                a_ver_outra = True
            else:
                self.sessao_fixada = None

        if not a_ver_outra:
            nome = self.estado.projeto
            etiqueta = self.estado.nome_sessao

        if not nome:
            return
        if len(nome) > 20:
            nome = nome[:19] + "\u2026"
        linha_pasta = "Folder: " + nome
        if a_ver_outra:
            linha_pasta += " \U0001f441"  # olho, sinal discreto de "a ver outra"

        if etiqueta:
            if len(etiqueta) > 22:
                etiqueta = etiqueta[:21] + "\u2026"
            linha_sessao = "Session: " + etiqueta

        y1, y2 = CHAO + 20, ALTURA - 6
        poligono_redondo(c, 14, y1, LARGURA - 14, y2, r=10,
                         fill=PROJETO_FUNDO, outline=PROJETO_BORDA, width=1)

        if etiqueta:
            c.create_text(CENTRO, y1 + (y2 - y1) * 0.32, text=linha_pasta,
                          font=self.fonte_projeto, fill=PROJETO_TEXTO)
            c.create_text(CENTRO, y1 + (y2 - y1) * 0.72, text=linha_sessao,
                          font=self.fonte_projeto, fill=cor["corpo"])
        else:
            # ainda sem nenhuma sessao com pedido feito: so a pasta,
            # centrada na caixa toda
            c.create_text(CENTRO, (y1 + y2) / 2, text=linha_pasta,
                          font=self.fonte_projeto, fill=PROJETO_TEXTO)

    def _desenhar_corpo(self, c, x, y, cor, st, agora):
        R = 36

        # antena: haste fina e uma bolinha no topo, como no ClodeBot
        pulso = (math.sin(agora * 6) + 1) / 2 if st in (WORKING, THINKING) else 0.3
        raio_luz = 2.5 + pulso * 1.5
        c.create_line(x, y - R + 6, x, y - R - 14, fill=CLASSIC_CONTORNO, width=2)
        c.create_oval(x - 5, y - R - 19, x + 5, y - R - 9,
                      fill="#ffffff", outline=CLASSIC_CONTORNO, width=2)
        c.create_oval(x - raio_luz, y - R - 14 - raio_luz,
                      x + raio_luz, y - R - 14 + raio_luz,
                      fill=cor["corpo"], outline="")

        # bracinhos, atras do corpo, brancos como o corpo.
        #
        # O create_line nao tem opcao "outline" como o create_oval, por
        # isso o contorno preto e feito a mao: primeiro a linha escura,
        # mais grossa, depois a clara por cima. A diferenca de largura e
        # que faz de contorno. Sem isto os bracos sao branco-creme sem
        # margem nenhuma e desaparecem por cima de uma janela branca —
        # so se viam por sorte, contra fundos escuros.
        #
        # Os dois contornos sao desenhados primeiro e so depois os dois
        # bracos, para que o contorno de um nunca fique por cima do
        # branco do outro quando se cruzam na animacao.
        aceno = math.sin(agora * (5 if st == WORKING else 1.4)) * (10 if st == WORKING else 4)
        esquerdo = (x - R + 4, y + 10, x - R - 10, y + 10 - aceno)
        direito = (x + R - 4, y + 10, x + R + 10, y + 10 + aceno)
        for pts in (esquerdo, direito):
            c.create_line(*pts, fill=CLASSIC_CONTORNO,
                          width=9 + BRACO_CONTORNO * 2, capstyle="round")
        for pts in (esquerdo, direito):
            c.create_line(*pts, fill=CLASSIC_BRACO, width=9, capstyle="round")

        # corpo, branco, como o ClodeBot
        c.create_oval(x - R, y - R, x + R, y + R,
                      fill=CLASSIC_CORPO, outline=CLASSIC_CONTORNO, width=2)
        # brilho no canto
        c.create_oval(x - R + 8, y - R + 6, x - R + 24, y - R + 18,
                      fill="#ffffff", outline="", stipple="gray50")

        self._desenhar_cara(c, x, y, cor, st, agora)

        # barra vertical no peito, tipo cursor de texto "|", na mesma
        # cor dinamica da cara (muda com o estado)
        px, py = x, y + R - 14
        c.create_line(px, py - 6, px, py + 6, fill=cor["corpo"], width=3, capstyle="round")

    def _desenhar_cara(self, c, x, y, cor, st, agora):
        # "ecra" escuro, onde vivem os olhos e a boca
        ex1, ey1, ex2, ey2 = x - 24, y - 18, x + 24, y + 10
        poligono_redondo(c, ex1, ey1, ex2, ey2, r=12,
                         fill=CLASSIC_ECRA, outline=CLASSIC_CONTORNO, width=2)

        piscar = agora < self.blink_ate
        olho_y = y - 6
        glow = cor["corpo"]
        for lado in (-11, 11):
            ox = x + lado
            if piscar:
                c.create_line(ox - 5, olho_y, ox + 5, olho_y,
                              fill=glow, width=3, capstyle="round")
                continue
            desvio = math.sin(agora * 2.4) * 2 if st in (WORKING, THINKING) else 0
            if st == WAITING:
                desvio = 0
            if st == WAITING:
                c.create_oval(ox - 5 + desvio, olho_y - 5, ox + 5 + desvio, olho_y + 5,
                              outline=glow, width=2)
            else:
                c.create_oval(ox - 4 + desvio, olho_y - 4, ox + 4 + desvio, olho_y + 4,
                              fill=glow, outline="")

        # boca, dentro do mesmo ecra
        if st == DONE:
            c.create_arc(x - 9, y - 2, x + 9, y + 8, start=200, extent=140,
                         style="arc", outline=glow, width=3)
        elif st == LOST:
            # boca virada para baixo: le-se como problema mesmo antes de
            # se ler o texto do balao
            c.create_arc(x - 9, y + 2, x + 9, y + 12, start=20, extent=140,
                         style="arc", outline=glow, width=3)
        elif st == WAITING:
            c.create_oval(x - 4, y, x + 4, y + 8, fill=glow, outline="")
        elif st == WORKING:
            c.create_line(x - 8, y + 4, x + 8, y + 4,
                          fill=glow, width=3, capstyle="round")
        else:
            c.create_line(x - 8, y + 4, x + 8, y + 4,
                          fill=glow, width=2, capstyle="round")

    def _desenhar_balao(self, c, topo_boneco):
        texto = self.frase

        item = c.create_text(
            CENTRO, 0, text=texto, width=LARGURA - 48,
            font=self.fonte, fill=BALAO_TEXTO, justify="center", anchor="n",
        )
        x1, y1, x2, y2 = c.bbox(item)
        altura_txt = y2 - y1
        largura_txt = x2 - x1

        pad = 12
        bx1 = CENTRO - largura_txt / 2 - pad
        bx2 = CENTRO + largura_txt / 2 + pad
        by2 = topo_boneco - 12
        by1 = by2 - altura_txt - pad * 2
        if by1 < 4:
            by1 = 4
            by2 = by1 + altura_txt + pad * 2

        c.coords(item, CENTRO, by1 + pad)

        balao = poligono_redondo(c, bx1, by1, bx2, by2, r=14,
                                 fill=BALAO_FUNDO, outline=BALAO_BORDA, width=1)
        bico = c.create_polygon(
            CENTRO - 9, by2 - 1, CENTRO + 9, by2 - 1, CENTRO, by2 + 11,
            fill=BALAO_FUNDO, outline=BALAO_FUNDO,
        )
        c.tag_lower(bico, item)
        c.tag_lower(balao, bico)

        self.balao_bbox = (bx1, by1, bx2, by2 + 11)  # inclui o bico
        self._atualizar_cursor()

    def _atualizar_cursor(self):
        """So muda o cursor quando o estado realmente muda, para nao
        chamar o Tk 14 vezes por segundo a toa."""
        desejado = "hand2" if self.balao_e_apoio else ""
        if desejado != self._cursor_actual:
            try:
                self.root.config(cursor=desejado)
            except tk.TclError:
                pass
            self._cursor_actual = desejado


def main():
    p = argparse.ArgumentParser(description="Um companheiro para o Claude Code.")
    p.add_argument("--demo", action="store_true",
                   help="simula uma sessão, sem precisar do Claude Code")
    p.add_argument("--lang", default="en", choices=sorted(IDIOMAS),
                   help="language for the phrases (default: en). Options: "
                        + ", ".join("%s=%s" % (k, v["nome"]) for k, v in IDIOMAS.items()))
    p.add_argument("--skin", default=None,
                   help="character skin folder name, e.g. clodebot. "
                        "Omit for the built in one")
    p.add_argument("--list-skins", action="store_true",
                   help="list the skins found and exit")
    args = p.parse_args()

    if args.list_skins:
        encontradas = skins_mod.descobrir(BASE)
        print("(default)  ClodeBot  \u2014 drawn in code, no image files")
        for sid in sorted(encontradas):
            sk = encontradas[sid]
            autor = (" by %s" % sk.autor) if sk.autor else ""
            print("%-9s %s%s  [%s]" % (sid, sk.nome, autor, sk.pasta))
        if not encontradas:
            print("(no custom skins added \u2014 see SKINS.md to make your own)")
        return

    if not reivindicar_bloqueio():
        print("Clode is already running.", file=sys.stderr)
        return

    root = tk.Tk()
    Clode(root, demo=args.demo, idioma=args.lang, skin=args.skin)
    root.mainloop()


if __name__ == "__main__":
    main()
