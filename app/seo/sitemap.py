from flask import Blueprint, Response, current_app
from datetime import datetime

seo_bp = Blueprint("seo", __name__)


@seo_bp.route("/sitemap.xml")
def sitemap():
    hoy = datetime.utcnow().strftime("%Y-%m-%d")
    urls = set()

    for rule in current_app.url_map.iter_rules():
        # Solo rutas GET
        if "GET" not in rule.methods:
            continue

        # Excluir rutas del panel de administración, estáticos y el propio sitemap
        if rule.rule.startswith(("/admin", "/static")) or rule.rule in ("/sitemap.xml", "/robots.txt"):
            continue

        # Excluir rutas con parámetros dinámicos
        if len(rule.arguments) > 0:
            continue

        urls.add(rule.rule)

    xml_items = []
    for ruta in sorted(urls):
        prioridad = "1.0" if ruta == "/" else ("0.5" if ruta.startswith("/footer") else "0.8")
        frecuencia = "daily" if ruta == "/" else ("monthly" if ruta.startswith("/footer") else "weekly")
        
        xml_items.append(f"""  <url>
    <loc>https://deportesdelaciudad.es{ruta}</loc>
    <lastmod>{hoy}</lastmod>
    <changefreq>{frecuencia}</changefreq>
    <priority>{prioridad}</priority>
  </url>""")

    xml = f"""<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
{chr(10).join(xml_items)}
</urlset>"""

    return Response(xml, mimetype="application/xml")

    """return Response(xml, mimetype="application/xml")"""
