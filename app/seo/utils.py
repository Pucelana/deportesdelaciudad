from datetime import datetime
from flask import current_app
from app.extensions import db
from app.models.resumenes import ResumenJornada

BASE_URL = "https://deportesdelaciudad.es"

EXCLUIR_ENDPOINTS = (
    "static",
    "login",
    "logout",
    "register",
    "perfil",
    "admin",
    "crear",
    "editar",
    "modificar",
    "eliminar",
    "api",
    "robots",
    "sitemap"
)

EXCLUIR_RUTAS_DATOS = (
    "/footer",
    "clasif_",
    "clasifi",
    "calendario_",
    "resultados_",
    "resultados2",
    "historial",
    "temporadas",
    "palmares",
    "copa",
    "supercopa",
    "playoff",
    "europa",
    "eurocup",
    "iberica",
    "sistema_ligas"
)


def excluir(rule):
    if "GET" not in rule.methods:
        return True

    if rule.arguments:
        return True

    ruta_lower = rule.rule.lower()
    if "/admin" in ruta_lower or "<" in ruta_lower or ">" in ruta_lower:
        return True

    for palabra in EXCLUIR_RUTAS_DATOS:
        if palabra in ruta_lower:
            return True

    endpoint = rule.endpoint.lower()
    for palabra in EXCLUIR_ENDPOINTS:
        if palabra in endpoint:
            return True

    return False


def obtener_fechas_resumenes():
    try:
        fechas = db.session.query(
            db.func.coalesce(
                ResumenJornada.fecha_inicio,
                ResumenJornada.fecha
            ).label("inicio")
        ).filter(
            ResumenJornada.publicado.is_(True)
        ).distinct().order_by(
            db.func.coalesce(
                ResumenJornada.fecha_inicio,
                ResumenJornada.fecha
            ).desc()
        ).all()

        return [f"/resumenes/{fila.inicio.isoformat()}" for fila in fechas if fila.inicio]
    except Exception:
        return []


def obtener_rutas(tipo=None):
    rutas = []

    for rule in current_app.url_map.iter_rules():
        if excluir(rule):
            continue

        ruta = rule.rule
        if "<" in ruta or ">" in ruta:
            continue

        if tipo is None:
            rutas.append(ruta)
            continue

        cat = categoria(ruta)
        if cat == tipo:
            rutas.append(ruta)

    if tipo in (None, "general"):
        rutas.append("/resumenes")
        rutas.extend(obtener_fechas_resumenes())

    return sorted(set(rutas))


def categoria(url):
    url = url.lower()

    if url == "/" or url.startswith("/seccion") or url.startswith("/resumenes"):
        return "general"

    if url.startswith("/footer") or url == "/resultados" or "sistema_ligas" in url:
        return "general"

    if "historial" in url or "temporadas" in url or "palmares" in url:
        return "historial"

    if "copa" in url or "supercopa" in url:
        return "copa"

    if "playoff" in url:
        return "playoff"

    if "europa" in url or "eurocup" in url or "iberica" in url:
        return "europa"

    if any(k in url for k in ("uemc", "aliados", "ponce", "cdsi_vall")):
        return "baloncesto"

    if any(k in url for k in ("aula", "recoletas")):
        return "balonmano"

    if any(k in url for k in ("panteras", "caja")):
        return "hockey"

    if any(k in url for k in ("vrac", "salvador", "salvador_fem")):
        return "rugby"

    if any(k in url for k in ("galvan", "vall_sala")):
        return "futsal"

    if any(k in url for k in ("futbol", "valladolid", "promesas", "rv_fem", "tordesillas", "simancas", "parquesol")):
        return "futbol"

    if any(k in url for k in ("vcv", "san_jose", "vacceas", "valcyl")):
        return "voley"

    return "otros"


def prioridad(url):
    url = url.lower()

    if url == "/":
        return "1.0"
    if url == "/resumenes" or url.startswith("/resumenes/"):
        return "0.95"
    if url.startswith("/seccion"):
        return "0.90"
    return "0.75"


def frecuencia(url):
    url = url.lower()

    if url == "/" or url == "/resumenes":
        return "daily"
    if url.startswith("/resumenes/") or url.startswith("/seccion"):
        return "weekly"
    return "monthly"


def ultima_modificacion():
    return datetime.utcnow().strftime("%Y-%m-%d")


def generar_xml(urls):
    xml = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
    ]

    for url in urls:
        xml.append(f"""  <url>
    <loc>{BASE_URL}{url}</loc>
    <lastmod>{ultima_modificacion()}</lastmod>
    <changefreq>{frecuencia(url)}</changefreq>
    <priority>{prioridad(url)}</priority>
  </url>""")

    xml.append("</urlset>")
    return "\n".join(xml)