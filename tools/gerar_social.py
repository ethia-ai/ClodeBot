# -*- coding: utf-8 -*-
"""
Gera a imagem de pre-visualizacao social (docs/social-preview.png).

E a imagem que o GitHub mostra quando alguem partilha o link do
repositorio no Twitter, LinkedIn, Slack, etc. Configura-se em
Settings -> Social preview. Tamanho recomendado: 1280x640.

Le as cores do buddy.py, tal como o gerador da legenda, para nunca
ficar dessincronizada do boneco a serio.

    pip install pillow cairosvg
    python3 tools/gerar_social.py
"""

import os
import re

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BUDDY = os.path.join(RAIZ, "buddy.py")
DESTINO = os.path.join(RAIZ, "docs", "social-preview.png")

L, A = 1280, 640


def ler_cores():
    src = open(BUDDY, encoding="utf-8").read()

    def const(nome):
        m = re.search(r'^%s = "(#[0-9a-fA-F]+)"' % nome, src, re.M)
        if not m:
            raise SystemExit("nao encontrei %s em buddy.py" % nome)
        return m.group(1)

    estados = dict(re.findall(
        r'(IDLE|THINKING|WORKING|WAITING|DONE|BACKGROUND|LOST):\s*'
        r'\{"corpo": "(#[0-9a-fA-F]{6})"', src))
    return {
        "corpo": const("CLASSIC_CORPO"),
        "contorno": const("CLASSIC_CONTORNO"),
        "ecra": const("CLASSIC_ECRA"),
        "fundo": const("CARTAO_FUNDO"),
        "estados": estados,
    }


def boneco(cx, cy, R, cor, c, boca="linha"):
    """Devolve os elementos SVG de um boneco centrado em (cx, cy)."""
    e = R / 36.0  # escala relativa ao tamanho original
    p = []
    # antena
    p.append('<line x1="%f" y1="%f" x2="%f" y2="%f" stroke="%s" stroke-width="%f"/>'
             % (cx, cy - R + 6 * e, cx, cy - R - 13 * e, c["contorno"], 2 * e))
    p.append('<circle cx="%f" cy="%f" r="%f" fill="white" stroke="%s" stroke-width="%f"/>'
             % (cx, cy - R - 13 * e, 5 * e, c["contorno"], 2 * e))
    p.append('<circle cx="%f" cy="%f" r="%f" fill="%s"/>'
             % (cx, cy - R - 13 * e, 2.5 * e, cor))
    # bracos
    for dx in (-1, 1):
        p.append('<line x1="%f" y1="%f" x2="%f" y2="%f" stroke="%s" '
                 'stroke-width="%f" stroke-linecap="round"/>'
                 % (cx + dx * (R - 4 * e), cy + 10 * e, cx + dx * (R + 10 * e),
                    cy + 6 * e, c["corpo"], 8 * e))
    # corpo
    p.append('<circle cx="%f" cy="%f" r="%f" fill="%s" stroke="%s" stroke-width="%f"/>'
             % (cx, cy, R, c["corpo"], c["contorno"], 2 * e))
    # ecra
    p.append('<rect x="%f" y="%f" width="%f" height="%f" rx="%f" fill="%s" '
             'stroke="%s" stroke-width="%f"/>'
             % (cx - 23 * e, cy - 17 * e, 46 * e, 27 * e, 11 * e,
                c["ecra"], c["contorno"], 2 * e))
    # olhos
    for lado in (-10, 10):
        p.append('<circle cx="%f" cy="%f" r="%f" fill="%s"/>'
                 % (cx + lado * e, cy - 6 * e, 4 * e, cor))
    # boca
    if boca == "feliz":
        p.append('<path d="M %f %f A %f %f 0 0 0 %f %f" fill="none" stroke="%s" stroke-width="%f"/>'
                 % (cx - 8 * e, cy + 2 * e, 8 * e, 5 * e, cx + 8 * e, cy + 2 * e, cor, 3 * e))
    elif boca == "triste":
        p.append('<path d="M %f %f A %f %f 0 0 1 %f %f" fill="none" stroke="%s" stroke-width="%f"/>'
                 % (cx - 8 * e, cy + 9 * e, 8 * e, 5 * e, cx + 8 * e, cy + 9 * e, cor, 3 * e))
    else:
        p.append('<line x1="%f" y1="%f" x2="%f" y2="%f" stroke="%s" '
                 'stroke-width="%f" stroke-linecap="round"/>'
                 % (cx - 7 * e, cy + 4 * e, cx + 7 * e, cy + 4 * e, cor, 3 * e))
    # barra do peito
    p.append('<line x1="%f" y1="%f" x2="%f" y2="%f" stroke="%s" '
             'stroke-width="%f" stroke-linecap="round"/>'
             % (cx, cy + R - 19 * e, cx, cy + R - 8 * e, cor, 3 * e))
    return p


def main():
    try:
        import cairosvg
    except ImportError:
        raise SystemExit("faltam dependencias: pip install pillow cairosvg")

    c = ler_cores()
    est = c["estados"]
    p = ['<rect width="%d" height="%d" fill="%s"/>' % (L, A, c["fundo"])]

    # boneco grande a esquerda, no estado "background" (o azul, que e o
    # mais caracteristico do projecto)
    p += boneco(300, 300, 130, est["BACKGROUND"], c)

    # balao de fala por cima dele
    p.append('<rect x="150" y="70" width="300" height="62" rx="24" fill="#faf9f5"/>')
    p.append('<path d="M 285 130 L 315 130 L 300 152 Z" fill="#faf9f5"/>')
    p.append('<text x="300" y="108" font-family="Helvetica,Arial" font-size="21" '
             'fill="#2b2a27" text-anchor="middle">Still running (1h04m12s)</text>')

    # barra do projecto, por baixo do boneco grande (elemento real do produto)
    p.append('<rect x="120" y="470" width="360" height="76" rx="16" '
             'fill="#0a0d0a" stroke="#2f2d28" stroke-width="1"/>')
    p.append('<text x="300" y="502" font-family="Menlo,monospace" font-size="17" '
             'fill="#c9c6bd" text-anchor="middle">Folder: my-project</text>')
    p.append('<text x="300" y="529" font-family="Menlo,monospace" font-size="17" '
             'fill="%s" text-anchor="middle">Session: run the nightly job</text>'
             % est["BACKGROUND"])

    # titulo e subtitulo a direita
    p.append('<text x="620" y="215" font-family="Helvetica,Arial" font-size="82" '
             'font-weight="bold" fill="#f2f1ec">ClodeBot</text>')
    p.append('<text x="620" y="272" font-family="Helvetica,Arial" font-size="27" '
             'fill="#8a8f98">A desktop companion for Claude Code</text>')

    # fila de estados pequenos, como legenda
    nomes = ["IDLE", "THINKING", "WORKING", "WAITING", "DONE", "BACKGROUND", "LOST"]
    x0, y0, passo = 660, 398, 88
    for i, nome in enumerate(nomes):
        boca = "feliz" if nome == "DONE" else ("triste" if nome == "LOST" else "linha")
        p += boneco(x0 + i * passo, y0, 30, est[nome], c, boca)

    p.append('<text x="620" y="500" font-family="Helvetica,Arial" font-size="20" '
             'fill="#8a8f98">Seven states, at a glance \u2014 including when a '
             'session dies</text>')
    p.append('<text x="620" y="530" font-family="Helvetica,Arial" font-size="20" '
             'fill="#8a8f98">and takes your background task with it.</text>')

    svg = '<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d">%s</svg>' % (
        L, A, "".join(p))

    os.makedirs(os.path.dirname(DESTINO), exist_ok=True)
    cairosvg.svg2png(bytestring=svg.encode(), write_to=DESTINO,
                     output_width=L, output_height=A)
    print("escrito %s (%dx%d)" % (DESTINO, L, A))


if __name__ == "__main__":
    main()
