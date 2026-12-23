"""Genera assets/header.svg: un campo de lirios araña dibujado con caracteres que se mece en bucle.

Renderiza los cuadros del modelo 3D, los convierte a caracteres y los apila en una tira que el SVG recorre con
una sola animación CSS. Pintar cada color por separado pesaría 6 MB, así que se incrusta una fuente a color
(COLR) hecha a medida: cada glifo ya trae su carácter, su tinta y su fondo, y un cuadro queda en texto plano.
Los códigos usan el bloque de kanji para que el navegador trate cada fila como un solo tramo de escritura.
Se ejecuta a mano; necesita numpy, opencv, pillow, fonttools y brotli:

    python scripts/cabecera.py [ruta/CascadiaMono.ttf]
"""

import base64
import io
import pathlib
import random
import sys
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache

import numpy as np
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

import caracteres
import lirios
from titulo import titulo

RAIZ = pathlib.Path(__file__).resolve().parent.parent
FUENTE = sys.argv[1] if len(sys.argv) > 1 else "C:/Windows/Fonts/CascadiaMono.ttf"

ANCHO_CELDA, ALTO_CELDA = caracteres.CELDA
COLUMNAS, FILAS = 200, 66
ANCHO, ALTO = COLUMNAS * ANCHO_CELDA, FILAS * ALTO_CELDA
CUADROS, SEGUNDOS = 96, 7.5
PRIMER_CODIGO = 0x4E00
SUELO = ALTO + 5


@lru_cache
def escena():
    # (semilla, x, y, radio, pie del tallo, profundidad, estambres por flor, fuerza de la brisa)
    campo = [
        (5, 292, 518, 61, 282, -400, 4, .8), (2, 475, 532, 54, 485, -300, 3, .8), (3, 96, 466, 92, 54, -200, 5, .9),
        (1, 666, 344, 141, 720, 0, 5, 1.0), (4, 904, 476, 87, 859, 300, 5, .9),
    ]
    plantas = [lirios.Planta(s, x, y, r, (pie, SUELO), z, e, b) for s, x, y, r, pie, z, e, b in campo]
    return lirios.Escena(plantas, ANCHO, ALTO, (caracteres.SX / ANCHO_CELDA, caracteres.SY / ALTO_CELDA))


def dibujar(indice):
    return escena().cuadro(indice / CUADROS)


def caer(rejilla, indice):
    """Pétalos sueltos: cada hilera cae un tramo exacto por vuelta, así el bucle no se nota."""
    letras, tintas, fondos = rejilla
    azar = random.Random(7)
    for hilera in range(9):
        x, desfase, tramo = azar.uniform(0, COLUMNAS), azar.uniform(0, 1), azar.choice((22, 33))
        amplitud, fase, signo = azar.uniform(1.5, 4), azar.uniform(0, 6.28), azar.choice((-1, 1))
        for paso in range(-1, FILAS // tramo + 1):
            y = (paso + desfase + indice / CUADROS) * tramo
            deriva = signo * y * .22 + amplitud * np.sin(2 * np.pi * (y / tramo) + fase)
            f, c = int(y), int((x + deriva) % COLUMNAS)
            if 0 <= f < FILAS and letras[f, c] == " " and fondos[f, c] == " ":
                letras[f, c] = "'`,.*"[int(y * .7 + hilera) % 5]
                tintas[f, c] = "bcj"[hilera % 3]
    return letras, tintas, fondos


def codificar(rejillas):
    """Asigna un código a cada combinación de carácter, tinta y fondo que aparece."""
    codigos, tira = {}, []
    for i, (letras, tintas, fondos) in enumerate(rejillas):
        filas = ""
        for f in range(FILAS):
            texto = ""
            for combinacion in zip(letras[f], tintas[f], fondos[f]):
                if combinacion[0] == " " and combinacion[2] == " ":
                    texto += " "
                else:
                    texto += chr(PRIMER_CODIGO + codigos.setdefault(combinacion, len(codigos)))
            limpio = texto.strip()
            if limpio:
                x = (len(texto) - len(texto.lstrip())) * ANCHO_CELDA
                filas += f'<tspan x="{x}" y="{(f + i * FILAS) * ALTO_CELDA + 7}">{limpio}</tspan>'
        tira.append(f"<text>{filas}</text>")
    return "".join(tira), codigos


def fuente_a_color(codigos):
    """Fuente de 9 px por em (100 unidades por píxel) con un glifo a color por combinación."""
    origen = instantiateVariableFont(TTFont(FUENTE), {"wght": 700})
    glifos, mapa = origen.getGlyphSet(), origen.getBestCmap()
    escala = ANCHO_CELDA * 100 / glifos[mapa[ord("@")]].width
    colores = caracteres.COLORES | caracteres.FONDOS
    lugar = {clave: i for i, clave in enumerate(colores)}

    formas = {".notdef": TTGlyphPen(None).glyph(), "space": TTGlyphPen(None).glyph()}
    pluma = TTGlyphPen(None)
    orilla = 24  # junta oscura entre celdas
    pluma.moveTo((orilla, orilla - 200))
    for punto in ((orilla, 700 - orilla), (ANCHO_CELDA * 100 - orilla, 700 - orilla), (ANCHO_CELDA * 100 - orilla, orilla - 200)):
        pluma.lineTo(punto)
    pluma.closePath()
    formas["celda"] = pluma.glyph()
    for letra in sorted({c[0] for c in codigos} - {" "}):
        calco, pluma = DecomposingRecordingPen(glifos), TTGlyphPen(None)
        glifos[mapa[ord(letra)]].draw(calco)
        calco.replay(TransformPen(pluma, (escala, 0, 0, escala, 0, 0)))
        formas[f"l{ord(letra)}"] = pluma.glyph()
    capas, cmap = {}, {32: "space"}
    for (letra, tinta, fondo), indice in codigos.items():
        nombre = f"k{indice}"
        formas[nombre] = formas["celda"]
        cmap[PRIMER_CODIGO + indice] = nombre
        capas[nombre] = ([("celda", lugar[fondo])] if fondo != " " else []) + (
            [(f"l{ord(letra)}", lugar[tinta])] if letra != " " else [])

    obra = FontBuilder(ALTO_CELDA * 100, isTTF=True)
    obra.setupGlyphOrder(list(formas))
    obra.setupCharacterMap(cmap)
    obra.setupGlyf(formas)
    obra.setupHorizontalMetrics({n: (ANCHO_CELDA * 100, getattr(obra.font["glyf"][n], "xMin", 0) or 0) for n in formas})
    obra.setupHorizontalHeader(ascent=700, descent=-200)
    obra.setupNameTable({"familyName": "lirio", "styleName": "Regular"})
    obra.setupOS2(sTypoAscender=700, sTypoDescender=-200, usWinAscent=700, usWinDescent=200)
    obra.setupPost(keepGlyphNames=False)
    obra.setupCOLR(capas, version=0)
    obra.setupCPAL([[tuple(int(c[i:i + 2], 16) / 255 for i in (1, 3, 5)) + (1.0,) for c in colores.values()]])
    obra.font.flavor = "woff2"
    salida = io.BytesIO()
    obra.font.save(salida)
    return base64.b64encode(salida.getvalue()).decode()


def renderizar():
    with ProcessPoolExecutor(8) as grupo:
        return list(grupo.map(dibujar, range(CUADROS), chunksize=6))


def main():
    imagenes = renderizar()
    conversor = caracteres.Conversor(FUENTE)
    for imagen in imagenes[-6:]:  # calienta la inercia para que el bucle cierre sin salto
        conversor.convertir(*imagen)
    rejillas = [caer(conversor.convertir(*imagen), i) for i, imagen in enumerate(imagenes)]
    tira, codigos = codificar(rejillas)
    datos = fuente_a_color(codigos)
    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="{ANCHO}" height="{ALTO}" viewBox="0 0 {ANCHO} {ALTO}" role="img" aria-label="agony">
<style>
@font-face{{font-family:lirio;src:url(data:font/woff2;base64,{datos})}}
.tira text{{font:{ALTO_CELDA}px lirio;white-space:pre}}
.tira{{animation:mecer {SEGUNDOS}s steps({CUADROS}) infinite}}
@keyframes mecer{{to{{transform:translateY(-{CUADROS * ALTO}px)}}}}
@media (prefers-reduced-motion:reduce){{.tira{{animation:none}}}}
</style>
<defs>
<clipPath id="marco"><rect width="{ANCHO}" height="{ALTO}" rx="7"/></clipPath>
<radialGradient id="halo"><stop offset="0" stop-color="#6a0a12" stop-opacity=".55"/><stop offset=".55" stop-color="#38050a" stop-opacity=".3"/><stop offset="1" stop-color="#000" stop-opacity="0"/></radialGradient>
</defs>
<g clip-path="url(#marco)">
<rect width="{ANCHO}" height="{ALTO}"/>
<ellipse cx="670" cy="360" rx="370" ry="280" fill="url(#halo)"/>
<ellipse cx="230" cy="540" rx="460" ry="170" fill="url(#halo)"/>
<g class="tira">{tira}</g>
{titulo()}
</g>
</svg>
"""
    destino = RAIZ / "assets" / "header.svg"
    destino.write_text(svg, encoding="utf-8", newline="\n")
    print(destino.name, f"{destino.stat().st_size / 1024:.0f} KB,", f"{len(codigos)} glifos,", f"fuente {len(datos) / 1024:.0f} KB")


if __name__ == "__main__":
    main()
