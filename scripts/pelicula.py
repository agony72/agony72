"""Empaqueta cuadros de caracteres en un SVG animado: una fuente a color a medida y una tira que corre en CSS."""

import base64
import io

from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen

FRANJA = 24   # filas por bloque de texto: así la misma zona del cuadro anterior cabe en la ventana de gzip
RESPIRO = 3   # filas vacías entre cuadros, para que un carácter grande no asome en el vecino


def mezcla(rampa, parte):
    lugar = parte * (len(rampa) - 1)
    a, b = rampa[int(lugar)], rampa[min(int(lugar) + 1, len(rampa) - 1)]
    resto = lugar - int(lugar)
    return "#" + "".join(f"{round(int(a[i:i + 2], 16) * (1 - resto) + int(b[i:i + 2], 16) * resto):02x}" for i in (1, 3, 5))


def fuente_a_color(celda, formas, caracteres):
    """`formas` son contornos por nombre y `caracteres` da a cada código su (forma, color).

    Mide 100 unidades por píxel; cada glifo va centrado en su celda y puede desbordarla.
    """
    ancho = celda[0] * 100
    colores = sorted({color for forma, color in caracteres.values()})
    marco = TTGlyphPen(None)  # caja que abarca lo que pueda desbordar el carácter más grande
    marco.moveTo((-500, -600))
    for punto in ((-500, 1200), (ancho + 500, 1200), (ancho + 500, -600)):
        marco.lineTo(punto)
    marco.closePath()
    vacio = TTGlyphPen(None).glyph()
    todas = {".notdef": vacio, "space": vacio, **formas}
    capas, mapa = {}, {32: "space"}
    for codigo, (forma, color) in caracteres.items():
        nombre = f"k{codigo:x}"
        todas[nombre], mapa[codigo] = marco.glyph(), nombre
        capas[nombre] = [(forma, colores.index(color))]

    obra = FontBuilder(1000, isTTF=True)
    obra.setupGlyphOrder(list(todas))
    obra.setupCharacterMap(mapa)
    obra.setupGlyf(todas)
    obra.setupHorizontalMetrics({n: (ancho, getattr(obra.font["glyf"][n], "xMin", 0) or 0) for n in todas})
    obra.setupHorizontalHeader(ascent=800, descent=-200)
    obra.setupNameTable({"familyName": "lirio", "styleName": "Regular"})
    obra.setupOS2(sTypoAscender=800, sTypoDescender=-200, usWinAscent=1200, usWinDescent=600)
    obra.setupPost(keepGlyphNames=False)
    obra.setupCOLR(capas, version=0)
    obra.setupCPAL([[tuple(int(c[i:i + 2], 16) / 255 for i in (1, 3, 5)) + (1.0,) for c in colores]])
    obra.font.flavor = "woff2"
    salida = io.BytesIO()
    obra.font.save(salida)
    return base64.b64encode(salida.getvalue()).decode()


def montar(cuadros, celda, fuente, segundos, etiqueta, corrida=0):
    """`cuadros` son listas de filas de texto; las filas impares se corren `corrida` píxeles."""
    filas, columnas = len(cuadros[0]), len(cuadros[0][0])
    paso, tira = filas + RESPIRO, ""
    for desde in range(0, filas, FRANJA):
        for i, cuadro in enumerate(cuadros):
            bloque = ""
            for f in range(desde, min(desde + FRANJA, filas)):
                texto = cuadro[f].rstrip()
                if texto:
                    margen = len(texto) - len(texto.lstrip())
                    x = margen * celda[0] + f % 2 * corrida
                    bloque += f'<tspan x="{x}" y="{(i * paso + f) * celda[1] + 4}">{texto[margen:]}</tspan>'
            tira += f"<text>{bloque}</text>" if bloque else ""
    ancho, alto = columnas * celda[0], filas * celda[1]
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{ancho}" height="{alto}" viewBox="0 0 {ancho} {alto}" role="img" aria-label="{etiqueta}">
<style>
@font-face{{font-family:lirio;src:url(data:font/woff2;base64,{fuente})}}
.tira text{{font:10px lirio;white-space:pre}}
.tira{{animation:mecer {segundos}s steps({len(cuadros)}) infinite}}
@keyframes mecer{{to{{transform:translateY(-{len(cuadros) * paso * celda[1]}px)}}}}
@media (prefers-reduced-motion:reduce){{.tira{{animation:none}}}}
</style>
<g class="tira">{tira}</g>
</svg>
"""
