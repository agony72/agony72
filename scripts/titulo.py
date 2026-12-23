"""El título «agony»: letra gótica teñida como los pétalos, con estambres que nacen de sus remates."""

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont

FUENTE = "C:/Windows/Fonts/OLDENGL.TTF"
X, BASE, TAMANO = 58, 178, 158

# Curvas de los estambres, en las mismas unidades del lienzo: (trazo, punta, giro de la antera).
ESTAMBRES = [
    ("M417 112C440 98 452 76 454 44", (454, 41), 8),
    ("M417 112C434 92 437 68 430 34", (429, 31), -24),
    ("M417 112C424 88 418 62 402 42", (400, 39), -44),
    ("M142 199C104 216 58 206 38 172", (37, 169), -20),
    ("M142 199C108 224 50 224 22 190", (20, 187), -38),
    ("M369 195C350 222 306 230 256 220", (252, 219), 80),
]


def titulo():
    fuente = TTFont(FUENTE)
    glifos, mapa = fuente.getGlyphSet(), fuente.getBestCmap()
    escala, x, ruta = TAMANO / fuente["head"].unitsPerEm, X, ""
    for letra in "agony":
        glifo = glifos[mapa[ord(letra)]]
        pluma = SVGPathPen(glifos, ntos=lambda v: f"{v:.1f}".removesuffix(".0"))
        glifo.draw(TransformPen(pluma, (escala, 0, 0, -escala, x, BASE)))
        ruta += pluma.getCommands()
        x += glifo.width * escala
    hilos = "".join(trazo for trazo, punta, giro in ESTAMBRES)
    anteras = "".join(
        f'<g transform="translate({px} {py}) rotate({giro})"><ellipse rx="6.4" ry="2.7" fill="#a8641a"/>'
        f'<ellipse cy="-.7" rx="5.8" ry="1.7" fill="#f6c25e"/></g>' for trazo, (px, py), giro in ESTAMBRES)
    return f"""<defs><linearGradient id="petalo" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#ff5a4d"/><stop offset=".38" stop-color="#ee1c25"/><stop offset="1" stop-color="#9c0b1c"/></linearGradient></defs>
<path d="{hilos}" fill="none" stroke="#e4505a" stroke-width="1.6" stroke-linecap="round"/>
<path d="{ruta}" fill="url(#petalo)" stroke="#ff9a8c" stroke-width=".9" stroke-opacity=".75"/>
{anteras}"""
