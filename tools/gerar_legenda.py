# -*- coding: utf-8 -*-
"""
Gera a imagem de legenda dos estados (docs/estados.png), usada no README.

Le as cores directamente do buddy.py, por isso a imagem nunca fica
dessincronizada do codigo: se mudares uma cor, corres isto outra vez e a
legenda acompanha.

    pip install pillow cairosvg
    python3 tools/gerar_legenda.py
"""

import os
import re

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BUDDY = os.path.join(RAIZ, "buddy.py")
DESTINO = os.path.join(RAIZ, "docs", "estados.png")

# largura/altura de cada boneco na folha
LARG, ALT = 150, 178

# estado -> (boca, descricao curta em baixo)
ESTADOS = [
    ("IDLE", "linha", "nothing running"),
    ("THINKING", "linha", "prompt sent"),
    ("WORKING", "linha", "tool running"),
    ("WAITING", "linha", "needs you"),
    ("DONE", "feliz", "turn finished"),
    ("BACKGROUND", "linha", "task in background"),
    ("LOST", "triste", "session died"),
]


def ler_cores():
    """Extrai as cores directamente do buddy.py."""
    src = open(BUDDY, encoding="utf-8").read()

    def const(nome):
        m = re.search(r'^%s = "(#[0-9a-fA-F]+)"' % nome, src, re.M)
        if not m:
            raise SystemExit("nao encontrei a constante %s em buddy.py" % nome)
        return m.group(1)

    estados = dict(re.findall(
        r'(IDLE|THINKING|WORKING|WAITING|DONE|BACKGROUND|LOST):\s*'
        r'\{"corpo": "(#[0-9a-fA-F]{6})"', src))
    if len(estados) != 7:
        raise SystemExit("esperava 7 estados em CORES, encontrei %d" % len(estados))

    return {
        "corpo": const("CLASSIC_CORPO"),
        "contorno": const("CLASSIC_CONTORNO"),
        "ecra": const("CLASSIC_ECRA"),
        "estados": estados,
    }


def svg_boneco(cor, boca, nome, descricao, c):
    x, y, R = LARG // 2, 82, 34
    p = ['<rect width="%d" height="%d" fill="#0d1117"/>' % (LARG, ALT)]
    # antena
    p.append('<line x1="%d" y1="%d" x2="%d" y2="%d" stroke="%s" stroke-width="2"/>'
             % (x, y - R + 6, x, y - R - 13, c["contorno"]))
    p.append('<circle cx="%d" cy="%d" r="5" fill="white" stroke="%s" stroke-width="2"/>'
             % (x, y - R - 13, c["contorno"]))
    p.append('<circle cx="%d" cy="%d" r="2.5" fill="%s"/>' % (x, y - R - 13, cor))
    # bracos
    for dx in (-1, 1):
        p.append('<line x1="%d" y1="%d" x2="%d" y2="%d" stroke="%s" '
                 'stroke-width="8" stroke-linecap="round"/>'
                 % (x + dx * (R - 4), y + 10, x + dx * (R + 10), y + 6, c["corpo"]))
    # corpo
    p.append('<circle cx="%d" cy="%d" r="%d" fill="%s" stroke="%s" stroke-width="2"/>'
             % (x, y, R, c["corpo"], c["contorno"]))
    # ecra da cara
    p.append('<rect x="%d" y="%d" width="46" height="27" rx="11" fill="%s" '
             'stroke="%s" stroke-width="2"/>' % (x - 23, y - 17, c["ecra"], c["contorno"]))
    # olhos
    for lado in (-10, 10):
        p.append('<circle cx="%d" cy="%d" r="4" fill="%s"/>' % (x + lado, y - 6, cor))
    # boca
    if boca == "triste":
        p.append('<path d="M %d %d A 8 5 0 0 1 %d %d" fill="none" stroke="%s" stroke-width="3"/>'
                 % (x - 8, y + 9, x + 8, y + 9, cor))
    elif boca == "feliz":
        p.append('<path d="M %d %d A 8 5 0 0 0 %d %d" fill="none" stroke="%s" stroke-width="3"/>'
                 % (x - 8, y + 2, x + 8, y + 2, cor))
    else:
        p.append('<line x1="%d" y1="%d" x2="%d" y2="%d" stroke="%s" '
                 'stroke-width="3" stroke-linecap="round"/>' % (x - 7, y + 4, x + 7, y + 4, cor))
    # barra do peito
    p.append('<line x1="%d" y1="%d" x2="%d" y2="%d" stroke="%s" '
             'stroke-width="3" stroke-linecap="round"/>' % (x, y + R - 19, x, y + R - 8, cor))
    # etiquetas
    p.append('<text x="%d" y="152" font-family="Helvetica,Arial" font-size="12" '
             'font-weight="bold" fill="%s" text-anchor="middle">%s</text>'
             % (x, cor, nome.title()))
    p.append('<text x="%d" y="169" font-family="Helvetica,Arial" font-size="10" '
             'fill="#8a8f98" text-anchor="middle">%s</text>' % (x, descricao))
    return '<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d">%s</svg>' % (
        LARG, ALT, "".join(p))


def main():
    try:
        import cairosvg
        from PIL import Image
    except ImportError:
        raise SystemExit("faltam dependencias: pip install pillow cairosvg")

    c = ler_cores()
    os.makedirs(os.path.dirname(DESTINO), exist_ok=True)

    temporarios = []
    for nome, boca, desc in ESTADOS:
        cor = c["estados"][nome]
        fp = os.path.join(os.path.dirname(DESTINO), "_tmp_%s.png" % nome)
        cairosvg.svg2png(bytestring=svg_boneco(cor, boca, nome, desc, c).encode(),
                         write_to=fp, output_width=LARG * 2, output_height=ALT * 2)
        temporarios.append(fp)

    imgs = [Image.open(f) for f in temporarios]
    folha = Image.new("RGBA", (sum(i.width for i in imgs), imgs[0].height), (13, 17, 23, 255))
    x = 0
    for i in imgs:
        folha.paste(i, (x, 0))
        x += i.width
    folha.save(DESTINO)

    for i in imgs:
        i.close()
    for f in temporarios:
        os.remove(f)

    print("escrito %s (%dx%d)" % (DESTINO, folha.width, folha.height))


if __name__ == "__main__":
    main()
