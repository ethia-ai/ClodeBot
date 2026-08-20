# -*- coding: utf-8 -*-
"""
Gera o GIF de demonstracao para o README (docs/demo.gif).

Anima o boneco a passar por uma sessao tipica: pedido, ferramenta a
correr, tarefa lancada em segundo plano, e a sessao a morrer a meio.

Le as cores do buddy.py e as frases do buddy_core.py, por isso o GIF
nunca fica dessincronizado do produto a serio.

Nota: isto e uma reconstituicao, nao uma gravacao de ecra. Uma gravacao
real (Cmd+Shift+5 no macOS) mostra melhor o produto no contexto, e vale
a pena substituir este GIF por uma quando houver oportunidade.

    pip install pillow cairosvg
    python3 tools/gerar_gif.py
"""

import math
import os
import re
import sys

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
BUDDY = os.path.join(RAIZ, "buddy.py")
DESTINO = os.path.join(RAIZ, "docs", "demo.gif")

L, A = 460, 300
FPS = 10  # quadros por segundo


def ler_cores():
    src = open(BUDDY, encoding="utf-8").read()

    def const(nome):
        return re.search(r'^%s = "(#[0-9a-fA-F]+)"' % nome, src, re.M).group(1)

    estados = dict(re.findall(
        r'(IDLE|THINKING|WORKING|WAITING|DONE|BACKGROUND|LOST):\s*'
        r'\{"corpo": "(#[0-9a-fA-F]{6})"', src))
    return {
        "corpo": const("CLASSIC_CORPO"),
        "contorno": const("CLASSIC_CONTORNO"),
        "ecra": const("CLASSIC_ECRA"),
        "fundo": const("CARTAO_FUNDO"),
        "projeto_fundo": const("PROJETO_FUNDO"),
        "projeto_borda": const("PROJETO_BORDA"),
        "projeto_texto": const("PROJETO_TEXTO"),
        "estados": estados,
    }


def escapar(t):
    return (t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))


def quadro(c, estado, frase, bob, sessao_cor, boca="linha"):
    cor = c["estados"][estado]
    cx, cy, R = L // 2, 150 + bob, 40
    p = ['<rect width="%d" height="%d" fill="%s"/>' % (L, A, c["fundo"])]

    # balao de fala
    largura = min(L - 40, max(150, len(frase) * 7 + 30))
    bx = (L - largura) / 2
    p.append('<rect x="%f" y="26" width="%f" height="40" rx="16" fill="#faf9f5"/>'
             % (bx, largura))
    p.append('<path d="M %f 64 L %f 64 L %d 80 Z" fill="#faf9f5"/>'
             % (cx - 9, cx + 9, cx))
    p.append('<text x="%d" y="52" font-family="Helvetica,Arial" font-size="13" '
             'fill="#2b2a27" text-anchor="middle">%s</text>' % (cx, escapar(frase)))

    # sombra
    p.append('<ellipse cx="%d" cy="%f" rx="%f" ry="5" fill="#000" opacity="0.35"/>'
             % (cx, 200, 42 - bob * 0.8))

    # antena
    p.append('<line x1="%d" y1="%f" x2="%d" y2="%f" stroke="%s" stroke-width="2"/>'
             % (cx, cy - R + 6, cx, cy - R - 14, c["contorno"]))
    p.append('<circle cx="%d" cy="%f" r="5" fill="white" stroke="%s" stroke-width="2"/>'
             % (cx, cy - R - 14, c["contorno"]))
    p.append('<circle cx="%d" cy="%f" r="2.5" fill="%s"/>' % (cx, cy - R - 14, cor))
    # bracos
    for dx in (-1, 1):
        p.append('<line x1="%f" y1="%f" x2="%f" y2="%f" stroke="%s" '
                 'stroke-width="9" stroke-linecap="round"/>'
                 % (cx + dx * (R - 4), cy + 10, cx + dx * (R + 11), cy + 6, c["corpo"]))
    # corpo
    p.append('<circle cx="%d" cy="%f" r="%d" fill="%s" stroke="%s" stroke-width="2"/>'
             % (cx, cy, R, c["corpo"], c["contorno"]))
    # ecra
    p.append('<rect x="%f" y="%f" width="52" height="30" rx="12" fill="%s" '
             'stroke="%s" stroke-width="2"/>'
             % (cx - 26, cy - 19, c["ecra"], c["contorno"]))
    for lado in (-11, 11):
        p.append('<circle cx="%f" cy="%f" r="4" fill="%s"/>' % (cx + lado, cy - 7, cor))
    if boca == "feliz":
        p.append('<path d="M %f %f A 9 6 0 0 0 %f %f" fill="none" stroke="%s" stroke-width="3"/>'
                 % (cx - 9, cy + 2, cx + 9, cy + 2, cor))
    elif boca == "triste":
        p.append('<path d="M %f %f A 9 6 0 0 1 %f %f" fill="none" stroke="%s" stroke-width="3"/>'
                 % (cx - 9, cy + 10, cx + 9, cy + 10, cor))
    else:
        p.append('<line x1="%f" y1="%f" x2="%f" y2="%f" stroke="%s" '
                 'stroke-width="3" stroke-linecap="round"/>'
                 % (cx - 8, cy + 4, cx + 8, cy + 4, cor))
    # barra do peito
    p.append('<line x1="%d" y1="%f" x2="%d" y2="%f" stroke="%s" '
             'stroke-width="3" stroke-linecap="round"/>'
             % (cx, cy + R - 20, cx, cy + R - 9, cor))

    # barra do projecto
    p.append('<rect x="60" y="228" width="%d" height="52" rx="10" fill="%s" '
             'stroke="%s" stroke-width="1"/>' % (L - 120, c["projeto_fundo"], c["projeto_borda"]))
    p.append('<text x="%d" y="250" font-family="Menlo,monospace" font-size="11" '
             'fill="%s" text-anchor="middle">Folder: my-project</text>'
             % (cx, c["projeto_texto"]))
    p.append('<text x="%d" y="269" font-family="Menlo,monospace" font-size="11" '
             'fill="%s" text-anchor="middle">Session: run the nightly job</text>'
             % (cx, sessao_cor))

    return '<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d">%s</svg>' % (
        L, A, "".join(p))


# guiao: (estado, frase, segundos, boca)
GUIAO = [
    ("IDLE",       "Here if you need me.",              1.4, "linha"),
    ("THINKING",   "Putting a plan together.",           1.6, "linha"),
    ("WORKING",    "Running a command (4s)",             1.8, "linha"),
    ("BACKGROUND", "Still running in the background",    2.4, "linha"),
    ("LOST",       "Session ended \u2014 your task was killed", 3.0, "triste"),
]


def main():
    try:
        import cairosvg
        from PIL import Image
    except ImportError:
        raise SystemExit("faltam dependencias: pip install pillow cairosvg")

    c = ler_cores()
    tmpdir = os.path.join(RAIZ, "docs", "_frames")
    os.makedirs(tmpdir, exist_ok=True)

    quadros = []
    t_global = 0.0
    for estado, frase, dur, boca in GUIAO:
        n = int(dur * FPS)
        for i in range(n):
            t = t_global + i / float(FPS)
            if estado == "LOST":
                # praticamente parado (sinaliza que algo esta errado), mas
                # com uma pulsacao minima: quadros identicos seriam fundidos
                # pelo GIF e o alarme desaparecia quase todo
                bob = math.sin(t * 5) * 0.6
            elif estado == "BACKGROUND":
                bob = math.sin(t * 1.2) * 4
            elif estado == "WORKING":
                bob = math.sin(t * 3.2) * 6
            else:
                bob = math.sin(t * 1.6) * 3
            # a linha da sessao acompanha a cor do estado
            cor_sessao = c["estados"][estado]
            svg = quadro(c, estado, frase, bob, cor_sessao, boca)
            fp = os.path.join(tmpdir, "f%04d.png" % len(quadros))
            cairosvg.svg2png(bytestring=svg.encode(), write_to=fp,
                             output_width=L, output_height=A)
            quadros.append(fp)
        t_global += dur

    imgs = [Image.open(f).convert("P", palette=Image.ADAPTIVE, colors=64)
            for f in quadros]
    imgs[0].save(DESTINO, save_all=True, append_images=imgs[1:],
                 duration=int(1000 / FPS), loop=0, optimize=False)
    for i in imgs:
        i.close()
    for f in quadros:
        os.remove(f)
    os.rmdir(tmpdir)

    tam = os.path.getsize(DESTINO) / 1024.0
    print("escrito %s (%d quadros, %.0f KB)" % (DESTINO, len(quadros), tam))


if __name__ == "__main__":
    main()
