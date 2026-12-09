"""Ícone do app: o "P de periféricos" (design/icones/letra-p/), desenhado com PIL em qualquer tamanho."""
from PIL import Image, ImageDraw


def imagem_icone(tamanho=64):
    """Ícone do app ("P de periféricos", design/icones/letra-p): P claro com miolo de recorte de espuma e ponto
    amarelo, sobre quadrado grafite. Mesma geometria dos SVG (grade 256); até 32 px usa a versão para tamanho
    pequeno (P maior, ponto maior). Desenhado em 4x e reduzido, para bordas lisas."""
    pequeno = tamanho <= 32
    g = 4 * max(tamanho, 64)
    s = g / 256
    k = 1 if pequeno else 0.84  # o P grande fica reduzido em volta do centro (letra-p-cor.svg)

    def pt(x, y, desloca=(3, -4)):
        return (((x + desloca[0]) - 128) * k + 128) * s, (((y + desloca[1]) - 128) * k + 128) * s

    def caixa(x0, y0, x1, y1, desloca=(3, -4)):
        return (*pt(x0, y0, desloca), *pt(x1, y1, desloca))

    fundo, ficha, trava = (38, 45, 50, 255), (238, 240, 237, 255), (242, 183, 5, 255)
    img = Image.new("RGBA", (g, g), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((0, 0, g - 1, g - 1), radius=56 * s, fill=fundo)
    d.rectangle(caixa(40, 32, 136, 176), fill=ficha)                    # corpo do P
    d.pieslice(caixa(64, 32, 208, 176), -90, 90, fill=ficha)            # barriga (raio 72)
    d.rectangle(caixa(40, 176, 88, 224), fill=ficha)                    # haste
    d.rounded_rectangle(caixa(88, 80, 160, 128), radius=24 * k * s, fill=fundo)  # miolo
    cx, cy, r = (98, 151, 19) if pequeno else (99, 152, 14)
    d.ellipse(caixa(cx - r, cy - r, cx + r, cy + r, (0, 0)), fill=trava)  # ponto na junta
    return img.resize((tamanho, tamanho), Image.LANCZOS)
