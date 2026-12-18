from flask import Blueprint, Response
from .utils import BASE_URL, obtener_rutas

sitemap_index_bp = Blueprint("sitemap_index", __name__)

@sitemap_index_bp.route("/sitemap.xml")
def sitemap_index():
    categorias = [
        "general",
        "baloncesto",
        "futbol",
        "balonmano",
        "hockey",
        "rugby",
        "futsal",
        "voley",
        "playoff",
        "copa",
        "europa",
        "historial",
        "resumenes"
    ]

    xml = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
    ]

    for cat in categorias:
        # Solo incluimos el subsitemap si realmente tiene URLs dentro
        if obtener_rutas(cat):
            xml.append(f"""  <sitemap>
    <loc>{BASE_URL}/sitemap_{cat}.xml</loc>
  </sitemap>""")

    xml.append("</sitemapindex>")
    return Response("\n".join(xml), mimetype="application/xml")