"""Genera las tarjetas SVG del perfil (estadísticas y lenguajes) con la paleta de los lirios araña.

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

FONDO = "#000000"
BORDE = "#4a0a10"
TEXTO = "#f3e6dc"
TENUE = "#a8918a"
ROJO = "#c4121e"
FILAMENTO = "#ee1c25"
ANTERA = "#e2a336"
IGNORADOS = {"Batchfile", "Inno Setup", "Dockerfile", "PLpgSQL"}
# Contornos de los rótulos: así se ven igual aunque el visitante no tenga fuentes japonesas.
KANJI = {
    # 記録
    "stats": (
        "M30.4 65.3H26L23.2 65.3Q23 65.3 22.9 65.3Q22.9 65.2 22.9 65V63.1Q22.9 62.9 23 62.8Q23 62.8 23.2 62.8L26 62.8"
        "H30L32.8 62.8Q33 62.8 33.1 62.8Q33.1 62.9 33.1 63.1L33.1 65.8V71.3L33.1 74Q33.1 74.2 33.1 74.3Q33 74.3 32.8 "
        "74.3H30.7Q30.5 74.3 30.5 74.2Q30.4 74.2 30.4 74V73.1H25.7V80Q25.7 80.9 26 81.1Q26.4 81.5 28.3 81.5Q30.8 81.5"
        " 31.3 80.9Q31.8 80.3 31.9 77.7Q32.5 78.1 33.7 78.4Q34.2 78.5 34.3 78.6Q34.4 78.7 34.4 79Q34.4 79.2 34.4 79.4"
        "Q34.2 82 33.3 83Q32.7 83.5 31.5 83.7Q30.3 84 28.1 84Q24.7 84 23.9 83.3Q23.2 82.7 23.2 80.9V73.7L23.1 70.9Q23"
        ".1 70.7 23.2 70.7Q23.2 70.6 23.4 70.6L26 70.7H30.4ZM21.3 83.8Q21.3 84 21.2 84Q21.2 84.1 21 84.1H19Q18.8 84.1"
        " 18.8 84Q18.8 84 18.8 83.8V83H15.7V84.2Q15.7 84.5 15.6 84.5Q15.6 84.5 15.4 84.5H13.5Q13.2 84.5 13.2 84.5Q13."
        "1 84.4 13.1 84.2L13.2 80.5V78.8L13.1 76.5Q13.1 76.3 13.2 76.2Q13.3 76.2 13.5 76.2L15.7 76.2H18.7L21 76.2Q21."
        "2 76.2 21.2 76.2Q21.3 76.3 21.3 76.5L21.2 78.4V80.2ZM18.8 78.4H15.7V80.9H18.8ZM14.9 65.9H19.2L21.9 65.9Q22.1"
        " 65.9 22.1 66.1V67.9Q22.1 68.1 22.1 68.2Q22 68.2 21.9 68.2L19.2 68.2H14.9L12.2 68.2Q12 68.2 12 68.2Q11.9 68."
        "1 11.9 67.9V66.1Q11.9 65.9 12.2 65.9ZM15.7 62.6H18.7L20.9 62.5Q21.2 62.5 21.2 62.6Q21.3 62.6 21.3 62.8V64.5Q"
        "21.3 64.7 21.2 64.7Q21.1 64.7 20.9 64.7L18.7 64.7H15.7L13.5 64.7Q13.3 64.7 13.2 64.7Q13.2 64.6 13.2 64.5V62."
        "8Q13.2 62.6 13.3 62.5Q13.3 62.5 13.5 62.5ZM15.9 72.8H18.6L20.7 72.8Q20.9 72.8 21 72.8Q21 72.9 21 73.1V74.7Q2"
        "1 74.9 20.9 74.9Q20.9 74.9 20.7 74.9L18.6 74.9H15.9L13.8 74.9Q13.5 74.9 13.5 74.7V73.1Q13.5 72.9 13.5 72.8Q1"
        "3.6 72.8 13.8 72.8ZM15.9 69.5H18.6L20.7 69.5Q20.9 69.5 21 69.5Q21 69.5 21 69.7V71.3Q21 71.5 20.9 71.6Q20.9 7"
        "1.6 20.7 71.6L18.6 71.6H15.9L13.8 71.6Q13.6 71.6 13.5 71.6Q13.5 71.5 13.5 71.3V69.7Q13.5 69.5 13.5 69.5Q13.6"
        " 69.5 13.8 69.5ZM23.5 106.8Q24.6 108 25.5 109.6Q25.6 109.7 25.6 109.8Q25.6 109.9 25.3 110.1L24.2 110.9Q24 11"
        "1.1 23.9 111.1Q23.8 111.1 23.7 110.9Q22.9 109.2 21.8 108.1Q21.7 107.9 21.7 107.9Q21.7 107.8 21.9 107.6L23 10"
        "6.7Q23.2 106.6 23.3 106.6Q23.3 106.6 23.5 106.8ZM18.5 112.7Q19.1 111.1 19.4 109.7Q19.5 109.4 19.5 108.8Q20.6"
        " 109.1 21.3 109.4Q21.6 109.5 21.6 109.7Q21.6 109.8 21.5 109.9Q21.3 110.1 21.1 110.5Q20.8 111.5 20.3 112.6Q20"
        ".1 113.2 19.9 113.2Q19.8 113.2 19.4 113Q19.1 112.8 18.5 112.7ZM23.6 116Q24.6 116 25.4 116Q26 116 26.2 115.9Q"
        "26.4 115.7 26.4 115.3V113.3Q24.3 114.9 22.9 115.7Q22.4 116 22.2 116.3Q22.1 116.5 21.9 116.5Q21.7 116.5 21.6 "
        "116.3Q21.2 115.7 20.6 114.6Q20.6 114.7 20.6 115Q20.6 115.6 20.4 115.7Q20.4 115.8 19.8 116Q17.1 116.8 14.1 11"
        "7.5Q13.5 117.7 13.2 117.8Q12.9 118 12.8 118Q12.5 118 12.4 117.7Q12 116.5 11.8 115.5Q13 115.4 14 115.3Q15.2 1"
        "15 15.7 114.9V108.1H15L12.5 108.1Q12.2 108.1 12.2 108.1Q12.1 108 12.1 107.8V106.2Q12.1 106 12.2 106Q12.3 105"
        ".9 12.5 105.9L15 106H15.7V104Q15 104 14.4 104.1Q14 104.1 14 104.1Q13.7 104.1 13.7 104Q13.7 104 13.7 103.8V10"
        "2.7L13.1 103.2Q12.8 103.5 12.6 103.5Q12.4 103.5 12.2 102.9Q11.9 102 11.4 101.2Q14.2 99.2 15.5 96.9Q15.9 96.2"
        " 16 95.6Q17 95.7 18.3 96Q18.7 96.1 18.7 96.3Q18.7 96.5 18.4 96.7L18.3 96.8Q19.4 98.2 21.8 99.9Q21.2 100.5 20"
        ".8 101.2Q20.5 101.8 20.4 101.8Q20.2 101.8 19.9 101.4Q18.2 99.9 17.2 98.6Q16 100.4 14.4 102Q14.7 102 16 102H1"
        "8L20.1 101.9Q20.3 101.9 20.4 102Q20.4 102 20.4 102.2V103.8Q20.4 104 20.4 104Q20.3 104.1 20.1 104.1L18.1 104V"
        "106H18.2L20.8 105.9H21V104.1Q21 103.9 21 103.9Q21.1 103.9 21.2 103.9L24.5 103.9H29.4L29.5 102.4H25.8L22.9 10"
        "2.4Q22.7 102.4 22.7 102.4Q22.6 102.3 22.6 102.1V100.5Q22.6 100.3 22.7 100.2Q22.7 100.2 22.9 100.2L25.8 100.3"
        "H29.6L29.7 98.8H25.1L22.3 98.8Q22.1 98.8 22.1 98.8Q22.1 98.7 22.1 98.5V96.8Q22.1 96.6 22.1 96.6Q22.2 96.6 22"
        ".3 96.6L25.1 96.6H29.1L31.9 96.6Q32.2 96.6 32.2 96.8Q32.2 96.8 32.2 96.9Q32.1 97.3 32.1 98Q32 98.8 32 98.9L3"
        "1.8 103.9L34.3 103.9Q34.5 103.9 34.6 103.9Q34.6 104 34.6 104.1V105.8Q34.6 106 34.6 106.1Q34.5 106.1 34.3 106"
        ".1L31 106.1H28.7Q29.2 108.1 30 109.6Q31.1 108.5 31.9 107.5Q32.2 107 32.4 106.6Q33.2 107.1 34 107.8Q34.3 108."
        "1 34.3 108.2Q34.3 108.4 33.9 108.6Q33.6 108.8 33.3 109.2Q32.5 110.2 31.2 111.4Q32.7 113.4 34.9 114.7Q34.3 11"
        "5.5 33.9 116.5Q33.7 117 33.5 117Q33.3 117 33 116.7Q29.9 114 28.6 110.3L28.7 115.9Q28.7 117.4 27.9 118Q27.2 1"
        "18.4 25.3 118.5Q25.1 118.5 25 118.5Q24.6 118.5 24.5 118.3Q24.5 118.2 24.4 117.7Q24.1 116.7 23.6 116ZM24.5 10"
        "6.1 21.2 106.1H21.1V107.8Q21.1 108.1 21 108.1Q21 108.1 20.8 108.1L18.2 108.1H18.1V114.4Q19.2 114.1 20.7 113."
        "5Q20.7 113.8 20.6 114.3L21.8 113.7Q23.8 112.6 26.4 110.6V106.1ZM14.3 109.3Q14.9 111.1 15.2 113Q15.2 113.1 15"
        ".2 113.2Q15.2 113.4 14.9 113.5L13.8 113.9Q13.6 114 13.5 114Q13.4 114 13.3 113.8Q13.1 111.7 12.5 110Q12.4 109"
        ".8 12.4 109.8Q12.4 109.6 12.8 109.5L13.9 109.1Q14.1 109.1 14.1 109.1Q14.2 109.1 14.3 109.3Z"
    ),
    # 言語
    "langs": (
        "M17.4 84.5H15.4Q15.1 84.5 15.1 84.4Q15.1 84.4 15.1 84.2L15.1 80.6V79.2L15.1 77.1Q15.1 76.8 15.1 76.8Q15.2 76"
        ".8 15.4 76.8L18.8 76.8H27.2L30.7 76.8Q30.9 76.8 30.9 76.8Q31 76.9 31 77.1L30.9 78.9V80.5L31 84.1Q31 84.3 30."
        "9 84.3Q30.9 84.3 30.7 84.3H28.6Q28.4 84.3 28.4 84.3Q28.3 84.2 28.3 84.1V83.3H17.7V84.2Q17.7 84.4 17.7 84.4Q1"
        "7.6 84.5 17.4 84.5ZM17.7 78.9V81.2H28.3V78.9ZM15.3 68.4 12.2 68.4Q12 68.4 12 68.4Q11.9 68.3 11.9 68.2V66.3Q1"
        "1.9 66 12 66Q12 66 12.2 66L15.3 66H30.8L33.9 66Q34.1 66 34.1 66Q34.2 66.1 34.2 66.3V68.2Q34.2 68.4 34.1 68.4"
        "Q34.1 68.4 33.9 68.4L30.8 68.4ZM18.9 64.7 15.5 64.7Q15.3 64.7 15.2 64.7Q15.2 64.6 15.2 64.4V62.7Q15.2 62.5 1"
        "5.2 62.5Q15.3 62.4 15.5 62.4L18.9 62.5H27.2L30.6 62.4Q30.8 62.4 30.9 62.5Q30.9 62.5 30.9 62.7V64.4Q30.9 64.6"
        " 30.8 64.7Q30.8 64.7 30.6 64.7L27.2 64.7ZM19.2 71.9 15.9 72Q15.7 72 15.6 71.9Q15.6 71.9 15.6 71.7V70Q15.6 69"
        ".8 15.9 69.8L19.2 69.8H26.9L30.2 69.8Q30.4 69.8 30.5 69.8Q30.5 69.8 30.5 70V71.7Q30.5 71.9 30.5 71.9Q30.4 72"
        " 30.2 72L26.9 71.9ZM19.2 75.4 15.9 75.4Q15.7 75.4 15.6 75.4Q15.6 75.3 15.6 75.2V73.5Q15.6 73.3 15.6 73.3Q15."
        "7 73.2 15.9 73.2L19.2 73.3H26.9L30.2 73.2Q30.4 73.2 30.5 73.3Q30.5 73.3 30.5 73.5V75.2Q30.5 75.4 30.5 75.4Q3"
        "0.4 75.4 30.2 75.4L26.9 75.4ZM25 98.6 21.8 98.7Q21.6 98.7 21.6 98.6Q21.5 98.6 21.5 98.4V96.7Q21.5 96.5 21.6 "
        "96.4Q21.6 96.4 21.8 96.4L25 96.5H30.5L33.7 96.4Q33.9 96.4 34 96.5Q34 96.5 34 96.7V98.4Q34 98.6 33.9 98.6Q33."
        "9 98.7 33.7 98.7L30.5 98.6H27.8Q27.5 100.1 27.3 100.9H29.1L31.9 100.9Q32.1 100.9 32.1 101Q32.2 101 32.2 101."
        "2L32.1 103V105.9L34.2 105.8Q34.5 105.8 34.5 106.1V107.8Q34.5 108.1 34.2 108.1L30.9 108.1H24.4L21.1 108.1Q20."
        "9 108.1 20.8 108.1Q20.8 108 20.8 107.8V106.1Q20.8 105.9 20.8 105.9Q20.9 105.8 21.1 105.8L23.4 105.9Q23.9 104"
        ".6 24.3 103Q23.5 103.1 22.8 103.1Q22.4 103.1 22.4 103.1Q22.2 103.1 22.1 103Q22.1 103 22.1 102.8V101.2Q22.1 1"
        "01 22.1 100.9Q22.2 100.9 22.4 100.9L24.9 100.9Q25.2 99.4 25.4 98.6ZM29.7 103H26.8Q26.3 105 26 105.9H29.7ZM24"
        ".4 118.5H22.5Q22.2 118.5 22.2 118.5Q22.2 118.4 22.2 118.2L22.2 114.3V112.6L22.2 110.1Q22.2 109.9 22.2 109.8Q"
        "22.3 109.8 22.5 109.8L25.4 109.8H29.8L32.7 109.8Q32.9 109.8 33 109.8Q33 109.9 33 110.1L32.9 112.3V114.2L33 1"
        "18.1Q33 118.3 32.9 118.4Q32.9 118.4 32.7 118.4H30.7Q30.5 118.4 30.5 118.4Q30.4 118.3 30.4 118.1V117.3H24.7V1"
        "18.2Q24.7 118.4 24.6 118.5Q24.6 118.5 24.4 118.5ZM24.7 112V115.2H30.4V112ZM20.3 117.8Q20.3 118 20.2 118Q20.2"
        " 118.1 20 118.1H18.2Q18 118.1 17.9 118Q17.9 118 17.9 117.8V117.1H15.1V118.2Q15.1 118.4 15.1 118.5Q15 118.5 1"
        "4.8 118.5H13Q12.8 118.5 12.8 118.5Q12.7 118.4 12.7 118.2L12.8 114.5V112.8L12.7 110.5Q12.7 110.2 12.8 110.2Q1"
        "2.8 110.2 13 110.2L15.3 110.2H17.7L20 110.2Q20.2 110.2 20.2 110.2Q20.3 110.3 20.3 110.5L20.2 112.4V114.2ZM17"
        ".9 112.3H15.1V115H17.9ZM14.6 100H18L20.6 99.9Q20.8 99.9 20.9 100Q20.9 100 20.9 100.2V102Q20.9 102.2 20.9 102"
        ".2Q20.8 102.3 20.6 102.3L18 102.2H14.6L11.9 102.3Q11.8 102.3 11.7 102.2Q11.7 102.2 11.7 102V100.2Q11.7 99.9 "
        "11.9 99.9ZM15.4 96.6H17.8L20 96.5Q20.2 96.5 20.3 96.6Q20.3 96.6 20.3 96.8V98.5Q20.3 98.7 20.3 98.7Q20.2 98.7"
        " 20 98.7L17.8 98.7H15.4L13.1 98.7Q12.9 98.7 12.9 98.7Q12.8 98.6 12.8 98.5V96.8Q12.8 96.6 12.9 96.5Q12.9 96.5"
        " 13.1 96.5ZM15.4 106.8H17.6L19.7 106.8Q19.9 106.8 19.9 106.8Q20 106.9 20 107.1V108.7Q20 108.9 19.9 108.9Q19."
        "9 109 19.7 109L17.6 108.9H15.4L13.3 109Q13.1 109 13.1 108.7V107.1Q13.1 106.9 13.1 106.8Q13.1 106.8 13.3 106."
        "8ZM15.4 103.5H17.6L19.7 103.5Q19.9 103.5 19.9 103.5Q20 103.6 20 103.8V105.4Q20 105.6 19.9 105.6Q19.9 105.6 1"
        "9.7 105.6L17.6 105.6H15.4L13.3 105.6Q13.1 105.6 13.1 105.6Q13.1 105.5 13.1 105.4V103.8Q13.1 103.5 13.1 103.5"
        "Q13.1 103.5 13.3 103.5Z"
    ),
}
FUENTE = "ui-monospace,'JetBrains Mono','Cascadia Code',Consolas,monospace"

CONSULTA = """
query($login: String!, $cursor: String) {
  user(login: $login) {
    createdAt
    pullRequests(states: MERGED) { totalCount }
    contributionsCollection {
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


def contar_commits(token):
    """Commits propios del último año. La gráfica de aportes solo desglosa los públicos; la búsqueda ve los privados."""
    desde = datetime.date.today() - datetime.timedelta(days=365)
    pedido = urllib.request.Request(
        f"https://api.github.com/search/commits?per_page=1&q=author:{USUARIO}+author-date:%3E={desde}",
        headers={"Authorization": f"bearer {token}", "User-Agent": "perfil-tarjetas"},
    )
    with urllib.request.urlopen(pedido, timeout=30) as respuesta:
        return json.load(respuesta)["total_count"]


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


def marco(ancho, alto, titulo, contenido):
    """Tarjeta negra con una faja roja a la izquierda, como el obi de un libro japonés."""
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{ancho}" height="{alto}" viewBox="0 0 {ancho} {alto}" role="img" aria-label="{escape(titulo)}">
  <style>text {{ font-family: {FUENTE}; }}</style>
  <clipPath id="borde"><rect width="{ancho}" height="{alto}" rx="6"/></clipPath>
  <g clip-path="url(#borde)">
    <rect width="{ancho}" height="{alto}" fill="{FONDO}"/>
    <rect width="46" height="{alto}" fill="{ROJO}"/>
    <path fill="{TEXTO}" d="{KANJI[titulo]}"/>
  </g>
  <rect x="0.5" y="0.5" width="{ancho - 1}" height="{alto - 1}" rx="5.5" fill="none" stroke="{BORDE}"/>
{contenido}
</svg>
"""


def tarjeta_estadisticas(usuario, commits):
    calendario = usuario["contributionsCollection"]["contributionCalendar"]
    en_curso, mas_larga = rachas(calendario["weeks"])
    filas = [
        ("contributions", calendario["totalContributions"], "last 365 days"),
        ("commits", commits, "last 365 days"),
        ("merged PRs", usuario["pullRequests"]["totalCount"], "all time"),
        ("current streak", f"{en_curso}d", f"best {mas_larga}d"),
        ("repositories", usuario["repositories"]["totalCount"], "owned"),
    ]
    lineas = []
    for indice, (nombre, valor, nota) in enumerate(filas):
        y = 40 + indice * 28
        lineas.append(
            f'  <text x="68" y="{y}" font-size="13" fill="{TENUE}">{nombre}</text>'
            f'<text x="262" y="{y}" text-anchor="end" font-size="16" fill="{TEXTO}" font-weight="bold">{valor}</text>'
            f'<text x="282" y="{y}" font-size="12" fill="{TENUE}">{nota}</text>'
        )
    return marco(420, 180, "stats", "\n".join(lineas))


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

    # Cada lenguaje es un estambre: el largo del filamento es su proporción y termina en la antera dorada.
    piezas = []
    mayor = primeros[0][1] if primeros else 1
    for indice, (nombre, tamano) in enumerate(primeros):
        y = 32 + indice * 25
        punta = 202 + max(142 * tamano / mayor, 3)
        piezas.append(
            f'  <text x="68" y="{y}" font-size="13" fill="{TEXTO}">{escape(nombre)}</text>'
            f'<path d="M202 {y - 4}H{punta:.1f}" stroke="{FILAMENTO}" stroke-width="2" stroke-linecap="round"/>'
            f'<ellipse rx="5.5" ry="2.6" fill="{ANTERA}" transform="translate({punta:.1f} {y - 4}) rotate(-62)"/>'
            f'<text x="402" y="{y}" text-anchor="end" font-size="12" fill="{TENUE}">{100 * tamano / total:.1f}%</text>'
        )
    return marco(420, 180, "langs", "\n".join(piezas))


def main():
    token = os.environ.get("GH_TOKEN")
    if not token:
        sys.exit("Falta la variable GH_TOKEN.")
    paginas = [consultar(token)]
    while paginas[-1]["repositories"]["pageInfo"]["hasNextPage"]:
        paginas.append(consultar(token, paginas[-1]["repositories"]["pageInfo"]["endCursor"]))
    SALIDA.mkdir(exist_ok=True)
    (SALIDA / "stats.svg").write_text(tarjeta_estadisticas(paginas[0], contar_commits(token)), encoding="utf-8", newline="\n")
    (SALIDA / "langs.svg").write_text(tarjeta_lenguajes(paginas), encoding="utf-8", newline="\n")
    print("Tarjetas generadas en", SALIDA)


if __name__ == "__main__":
    main()
