"""Prepara as imagens do instalador: o Inno Setup não abre GIF, então cada quadro vira um PNG."""
from multiprocessing import Pool
from pathlib import Path

from PIL import Image

from personagem import CENA, VOLTA, danca, pose

AQUI = Path(__file__).parent
SAIDA = AQUI / "figuras"


def guarda(quadro):
    nome, cena, k = quadro
    cena(k).quantize(128, dither=Image.Dither.NONE).save(SAIDA / nome, optimize=True)


if __name__ == "__main__":
    SAIDA.mkdir(exist_ok=True)
    with Pool() as p:
        p.map(guarda, [(f"b{k:03}.png", danca, k) for k in range(VOLTA)] + [(f"c{k:03}.png", pose, k) for k in range(CENA)] + [("lado.png", danca, 12)])
    g, quadros = Image.open(AQUI / "gato.gif"), []
    for k in range(0, g.n_frames, 2):  # 75 quadros de 62 ms bastam para a dança inteira
        g.seek(k)
        quadros.append(g.convert("RGBA"))
    caixas = list(zip(*(q.getbbox() for q in quadros)))
    caixa = min(caixas[0]), min(caixas[1]), max(caixas[2]), max(caixas[3])
    for k, q in enumerate(quadros):
        q.crop(caixa).save(SAIDA / f"gato{k:02}.png")
    bravo = Image.open(AQUI / "gato_bravo.png").convert("RGBA")
    bravo.thumbnail((133, 150))
    quadro = Image.new("RGBA", (caixa[2] - caixa[0], caixa[3] - caixa[1]))  # do mesmo tamanho dos outros
    quadro.alpha_composite(bravo, ((quadro.width - bravo.width) // 2, quadro.height - bravo.height))
    quadro.save(SAIDA / "bravo.png")
    canto = Image.new("RGBA", (116, 116))  # folga em volta, para não grudar na borda da janela
    canto.alpha_composite(Image.open(AQUI.parent / "mocap.png").convert("RGBA").resize((88, 88), Image.Resampling.LANCZOS), (14, 14))
    canto.save(SAIDA / "canto.png")
