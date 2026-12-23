"""Dibuja las piezas fijas del perfil: tecnologías con el nombre apilado, las cuatro áreas y los proyectos tachados.

Solo grises de GitHub, en versión oscura y clara. Se ejecuta a mano y necesita fonttools y Cascadia Mono (OFL);
los logos de iconos.json son de Simple Icons (CC0) y el de PowerShell está dibujado aquí:

    python scripts/piezas.py [ruta/CascadiaMono.ttf]
"""

import json
import pathlib
import sys

from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

RAIZ = pathlib.Path(__file__).resolve().parent.parent
FUENTE = sys.argv[1] if len(sys.argv) > 1 else "C:/Windows/Fonts/CascadiaMono.ttf"
ANCHO = 850
AIRE = 30  # margen inferior dentro del SVG: GitHub recorta los saltos de línea del README

TEMAS = {
    "oscuro": {"texto": "#e6edf3", "tenue": "#8b949e", "tacha": "#30363d"},
    "claro": {"texto": "#1f2328", "tenue": "#59636e", "tacha": "#1f2328"},
}
TECNOLOGIAS = ["python", "django", "typescript", "react", "postgres", "redis", "docker", "tailwind", "vite",
               "linux", "bash", "powershell", "git"]
AREAS = [
    ("backend", "django · drf · celery"),
    ("security", "hardening · 2fa · audits"),
    ("frontend", "react · typescript"),
    ("ops", "docker · postgres · ci"),
]
# Repos privados sin nombre. El largo de cada tachadura es inventado: no delata cuántas letras tapa.
PROYECTOS = [
    (148, "multi-tenant crm", "django · celery · postgres"),
    (96, "encrypted account vault", "python · dpapi · gpl fork"),
    (124, "plain text to word reports", "python · pyqt6"),
    (170, "reforestation tracker", "django · drf · mysql"),
]
POWERSHELL = ("M6.2 3.2h16.1c.9 0 1.5.8 1.3 1.7l-3.2 14.2c-.2 1-1.1 1.7-2.1 1.7H1.7c-.9 0-1.5-.8-1.3-1.7"
              "L3.6 4.9c.2-1 1.5-1.7 2.6-1.7zM8 6.3l-1.3 1.5 4.7 4.2-6.3 4.5 1.1 1.6 8-5.8v-1.2zM12.3 16v1.9h5.6V16z")


class Letra:
    """Convierte texto en trazos para que se vea igual en cualquier equipo."""

    def __init__(self, peso):
        fuente = instantiateVariableFont(TTFont(FUENTE), {"wght": peso})
        self.glifos, self.mapa, self.em = fuente.getGlyphSet(), fuente.getBestCmap(), fuente["head"].unitsPerEm

    def trazo(self, texto, x, y, tamano, centrar=False):
        escala, ruta = tamano / self.em, ""
        for caracter in texto:
            glifo = self.glifos[self.mapa[ord(caracter)]]
            inicio = x
            if centrar:
                caja = BoundsPen(self.glifos)
                glifo.draw(caja)
                inicio = x - (caja.bounds[0] + caja.bounds[2]) / 2 * escala
            pluma = SVGPathPen(self.glifos, ntos=lambda v: f"{v:.1f}".removesuffix(".0"))
            glifo.draw(TransformPen(pluma, (escala, 0, 0, -escala, inicio, y)))
            ruta += pluma.getCommands()
            x += glifo.width * escala
        return ruta


def lienzo(alto, etiqueta, contenido):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{ANCHO}" height="{alto}" viewBox="0 0 {ANCHO} {alto}" '
            f'role="img" aria-label="{etiqueta}">\n{contenido}\n</svg>\n')


def tecnologias(letra, tema):
    """Cada nombre cuelga de su logo con las letras derechas, una debajo de la otra."""
    iconos = json.loads((RAIZ / "scripts" / "iconos.json").read_text(encoding="utf-8")) | {"powershell": POWERSHELL}
    paso, renglon = ANCHO / len(TECNOLOGIAS), 15.5
    logos, nombres = "", ""
    for indice, nombre in enumerate(TECNOLOGIAS):
        x = (indice + .5) * paso
        logos += f'<path transform="translate({x - 12:.1f} 4)" d="{iconos[nombre]}"/>'
        for fila, caracter in enumerate(nombre):
            nombres += letra.trazo(caracter, x, 52 + fila * renglon, 14.5, centrar=True)
    alto = round(52 + (max(map(len, TECNOLOGIAS)) - 1) * renglon + 8 + AIRE)
    return lienzo(alto, ", ".join(TECNOLOGIAS),
                  f'<g fill="{tema["tenue"]}">{logos}</g>\n<path fill="{tema["texto"]}" d="{nombres}"/>')


def areas(fuerte, normal, tema):
    paso = ANCHO / len(AREAS)
    nombres = "".join(fuerte.trazo(nombre, 12 + i * paso, 18, 15) for i, (nombre, detalle) in enumerate(AREAS))
    detalles = "".join(normal.trazo(detalle, 12 + i * paso, 40, 12.5) for i, (nombre, detalle) in enumerate(AREAS))
    return lienzo(48 + AIRE, "; ".join(f"{nombre}: {detalle}" for nombre, detalle in AREAS),
                  f'<path fill="{tema["texto"]}" d="{nombres}"/>\n<path fill="{tema["tenue"]}" d="{detalles}"/>')


def proyectos(normal, tema):
    paso, renglon = ANCHO / len(AREAS), 31
    lineas = [(14 + i * renglon, *proyecto) for i, proyecto in enumerate(PROYECTOS)]
    tachas = "".join(f'<rect x="12" y="{y - 12}" width="{ancho}" height="16"/>' for y, ancho, que, con in lineas)
    detalles = "".join(normal.trazo(que, 12 + paso, y, 14) for y, ancho, que, con in lineas)
    medios = "".join(normal.trazo(con, 12 + 3 * paso, y, 12.5) for y, ancho, que, con in lineas)
    return lienzo(lineas[-1][0] + 8 + AIRE, "redacted projects: " + "; ".join(f"{que}, {con}" for a, que, con in PROYECTOS),
                  f'<g fill="{tema["tacha"]}">{tachas}</g>\n<path fill="{tema["texto"]}" d="{detalles}"/>\n'
                  f'<path fill="{tema["tenue"]}" d="{medios}"/>')


if __name__ == "__main__":
    fuerte, normal = Letra(600), Letra(400)
    for nombre, tema in TEMAS.items():
        for archivo, dibujo in (("stack", tecnologias(normal, tema)), ("areas", areas(fuerte, normal, tema)),
                                ("projects", proyectos(normal, tema))):
            destino = RAIZ / "assets" / f"{archivo}-{nombre}.svg"
            destino.write_text(dibujo, encoding="utf-8", newline="\n")
            print(destino.name, f"{destino.stat().st_size / 1024:.0f} KB")
