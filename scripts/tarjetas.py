"""Genera las tarjetas SVG del perfil (estadísticas y lenguajes) en los grises de GitHub, para tema oscuro y claro.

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

TEMAS = {
    "oscuro": {"texto": "#e6edf3", "tenue": "#8b949e", "linea": "#6e7681"},
    "claro": {"texto": "#1f2328", "tenue": "#59636e", "linea": "#818b98"},
}
ANCHO = 540
IGNORADOS = {"Batchfile", "Inno Setup", "Dockerfile", "PLpgSQL"}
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


def lienzo(alto, titulo, tema, contenido):
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{ANCHO}" height="{alto}" viewBox="0 0 {ANCHO} {alto}" role="img" aria-label="{escape(titulo)}">
  <style>text {{ font: 14px {FUENTE}; fill: {tema["tenue"]}; }} .v {{ fill: {tema["texto"]}; }}</style>
{contenido}
</svg>
"""


def tarjeta_estadisticas(usuario, commits, tema):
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
        y = 20 + indice * 28
        lineas.append(f'  <text x="12" y="{y}">{nombre}</text><text class="v" x="182" y="{y}">{valor}</text>'
                      f'<text x="252" y="{y}">{nota}</text>')
    return lienzo(144, "stats", tema, "\n".join(lineas))


def tarjeta_lenguajes(paginas, tema):
    tamanos = {}
    for pagina in paginas:
        for repo in pagina["repositories"]["nodes"]:
            for borde in repo["languages"]["edges"]:
                nombre = borde["node"]["name"]
                if nombre not in IGNORADOS:
                    tamanos[nombre] = tamanos.get(nombre, 0) + borde["size"]
    total = sum(tamanos.values()) or 1
    primeros = sorted(tamanos.items(), key=lambda par: par[1], reverse=True)[:6]
    mayor = primeros[0][1] if primeros else 1
    lineas = []
    for indice, (nombre, tamano) in enumerate(primeros):
        y = 20 + indice * 28
        fin = 252 + max(240 * tamano / mayor, 2)
        lineas.append(f'  <text x="12" y="{y}">{escape(nombre)}</text><text class="v" x="182" y="{y}">{100 * tamano / total:.1f}%</text>'
                      f'<path d="M252 {y - 4.5}H{fin:.1f}" stroke="{tema["linea"]}" stroke-width="3" stroke-linecap="round"/>')
    return lienzo(172, "languages", tema, "\n".join(lineas))


def main():
    token = os.environ.get("GH_TOKEN")
    if not token:
        sys.exit("Falta la variable GH_TOKEN.")
    paginas = [consultar(token)]
    while paginas[-1]["repositories"]["pageInfo"]["hasNextPage"]:
        paginas.append(consultar(token, paginas[-1]["repositories"]["pageInfo"]["endCursor"]))
    SALIDA.mkdir(exist_ok=True)
    commits = contar_commits(token)
    for nombre, tema in TEMAS.items():
        for archivo, dibujo in (("stats", tarjeta_estadisticas(paginas[0], commits, tema)), ("langs", tarjeta_lenguajes(paginas, tema))):
            (SALIDA / f"{archivo}-{nombre}.svg").write_text(dibujo, encoding="utf-8", newline="\n")
    print("Tarjetas generadas en", SALIDA)


if __name__ == "__main__":
    main()
