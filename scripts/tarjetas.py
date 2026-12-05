"""Genera las tarjetas SVG del perfil (estadísticas y lenguajes) con la paleta sakura oscuro.

Lee la API GraphQL de GitHub con el token de la variable GH_TOKEN. Con un token que vea los repos
privados, los lenguajes y las cifras incluyen ese trabajo. Solo usa la biblioteca estándar.
"""

import datetime
import json
import os
import pathlib
import sys
import urllib.request
from xml.sax.saxutils import escape

USUARIO = os.environ.get("GH_USER", "agony72")
SALIDA = pathlib.Path(__file__).resolve().parent.parent / "assets"

FONDO = "#191724"
BORDE = "#26233a"
TEXTO = "#e0def4"
TENUE = "#6e6a86"
ROSA = "#eb6f92"
ORO = "#f6c177"
IRIS = "#c4a7e7"
COLORES_LENGUAJE = [ROSA, ORO, IRIS, "#9ccfd8", "#31748f", "#ebbcba"]
IGNORADOS = {"Batchfile", "Inno Setup", "Dockerfile", "PLpgSQL"}
FUENTE = "ui-monospace,'JetBrains Mono','Cascadia Code',Consolas,monospace"

CONSULTA = """
query($login: String!, $cursor: String) {
  user(login: $login) {
    createdAt
    pullRequests(states: MERGED) { totalCount }
    contributionsCollection {
      totalCommitContributions
      restrictedContributionsCount
      contributionCalendar {
        totalContributions
        weeks { contributionDays { date contributionCount } }
      }
    }
    repositories(first: 100, after: $cursor, ownerAffiliations: OWNER, isFork: false) {
      totalCount
      pageInfo { hasNextPage endCursor }
      nodes {
        languages(first: 12, orderBy: {field: SIZE, direction: DESC}) {
          edges { size node { name } }
        }
      }
    }
  }
}
"""


def consultar(token, cursor=None):
    cuerpo = json.dumps({"query": CONSULTA, "variables": {"login": USUARIO, "cursor": cursor}})
    pedido = urllib.request.Request(
        "https://api.github.com/graphql",
        data=cuerpo.encode(),
        headers={"Authorization": f"bearer {token}", "User-Agent": "perfil-tarjetas"},
    )
    with urllib.request.urlopen(pedido, timeout=30) as respuesta:
        datos = json.load(respuesta)
    if "errors" in datos:
        sys.exit(f"La API respondió con errores: {datos['errors']}")
    return datos["data"]["user"]


def rachas(semanas):
    dias = [d for semana in semanas for d in semana["contributionDays"]]
    hoy = datetime.date.today().isoformat()
    dias = [d for d in dias if d["date"] <= hoy]
    mas_larga = actual = 0
    for dia in dias:
        actual = actual + 1 if dia["contributionCount"] > 0 else 0
        mas_larga = max(mas_larga, actual)
    # La racha en curso no se corta si hoy todavía no hay aportes.
    en_curso = 0
    for indice, dia in enumerate(reversed(dias)):
        if dia["contributionCount"] > 0:
            en_curso += 1
        elif indice > 0:
            break
    return en_curso, mas_larga


def marco(ancho, alto, titulo, kanji, contenido):
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{ancho}" height="{alto}" viewBox="0 0 {ancho} {alto}" role="img" aria-label="{escape(titulo)}">
  <style>
    text {{ font-family: {FUENTE}; }}
    .aparece {{ opacity: 0; animation: aparecer .6s ease-out forwards; }}
    @keyframes aparecer {{ to {{ opacity: 1; }} }}
    @media (prefers-reduced-motion: reduce) {{ .aparece {{ animation: none; opacity: 1; }} }}
  </style>
  <rect x="0.5" y="0.5" width="{ancho - 1}" height="{alto - 1}" rx="10" fill="{FONDO}" stroke="{BORDE}"/>
  <text x="{ancho - 22}" y="{alto - 18}" text-anchor="end" font-size="64" fill="{BORDE}">{kanji}</text>
  <text x="24" y="34" font-size="13" fill="{ROSA}">「 {escape(titulo)} 」</text>
  <line x1="24" y1="46" x2="{ancho - 24}" y2="46" stroke="{BORDE}"/>
{contenido}
</svg>
"""


def tarjeta_estadisticas(usuario):
    aportes = usuario["contributionsCollection"]
    calendario = aportes["contributionCalendar"]
    en_curso, mas_larga = rachas(calendario["weeks"])
    filas = [
        ("contributions", calendario["totalContributions"], "last 365 days"),
        ("commits", aportes["totalCommitContributions"], "last 365 days"),
        ("merged PRs", usuario["pullRequests"]["totalCount"], "all time"),
        ("current streak", f"{en_curso}d", f"best {mas_larga}d"),
        ("repositories", usuario["repositories"]["totalCount"], "owned"),
    ]
    lineas = []
    for indice, (nombre, valor, nota) in enumerate(filas):
        y = 74 + indice * 22
        lineas.append(
            f'  <g class="aparece" style="animation-delay:{indice * 0.08:.2f}s">'
            f'<text x="24" y="{y}" font-size="12" fill="{TENUE}">▸ {nombre}</text>'
            f'<text x="190" y="{y}" font-size="13" fill="{TEXTO}" font-weight="bold">{valor}</text>'
            f'<text x="260" y="{y}" font-size="11" fill="{TENUE}">{nota}</text></g>'
        )
    return marco(420, 180, "stats", "統計", "\n".join(lineas))


def tarjeta_lenguajes(usuarios_paginas):
    tamanos = {}
    for pagina in usuarios_paginas:
        for repo in pagina["repositories"]["nodes"]:
            for borde in repo["languages"]["edges"]:
                nombre = borde["node"]["name"]
                if nombre not in IGNORADOS:
                    tamanos[nombre] = tamanos.get(nombre, 0) + borde["size"]
    total = sum(tamanos.values()) or 1
    primeros = sorted(tamanos.items(), key=lambda par: par[1], reverse=True)[:6]

    piezas = []
    x = 24.0
    ancho_barra = 372
    for indice, (nombre, tamano) in enumerate(primeros):
        largo = max(ancho_barra * tamano / total, 3)
        piezas.append(
            f'  <rect x="{x:.1f}" y="62" width="{largo:.1f}" height="8" fill="{COLORES_LENGUAJE[indice]}"/>'
        )
        x += largo
    piezas.insert(0, f'  <clipPath id="barra"><rect x="24" y="62" width="{ancho_barra}" height="8" rx="4"/></clipPath><g clip-path="url(#barra)">')
    piezas.append("  </g>")

    for indice, (nombre, tamano) in enumerate(primeros):
        columna, fila = indice % 2, indice // 2
        cx = 24 + columna * 190
        cy = 100 + fila * 24
        piezas.append(
            f'  <g class="aparece" style="animation-delay:{indice * 0.08:.2f}s">'
            f'<circle cx="{cx + 5}" cy="{cy - 4}" r="4" fill="{COLORES_LENGUAJE[indice]}"/>'
            f'<text x="{cx + 16}" y="{cy}" font-size="12" fill="{TEXTO}">{escape(nombre)}</text>'
            f'<text x="{cx + 160}" y="{cy}" text-anchor="end" font-size="11" fill="{TENUE}">{100 * tamano / total:.1f}%</text></g>'
        )
    return marco(420, 180, "languages", "言語", "\n".join(piezas))


def main():
    token = os.environ.get("GH_TOKEN")
    if not token:
        sys.exit("Falta la variable GH_TOKEN.")
    paginas = [consultar(token)]
    while paginas[-1]["repositories"]["pageInfo"]["hasNextPage"]:
        paginas.append(consultar(token, paginas[-1]["repositories"]["pageInfo"]["endCursor"]))
    SALIDA.mkdir(exist_ok=True)
    (SALIDA / "stats.svg").write_text(tarjeta_estadisticas(paginas[0]), encoding="utf-8")
    (SALIDA / "langs.svg").write_text(tarjeta_lenguajes(paginas), encoding="utf-8")
    print("Tarjetas generadas en", SALIDA)


if __name__ == "__main__":
    main()
