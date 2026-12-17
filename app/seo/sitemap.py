from flask import Blueprint, Response
from .utils import obtener_rutas, generar_xml

seo_bp = Blueprint("seo", __name__)


@seo_bp.route("/sitemap.xml")
def sitemap():
    urls = obtener_rutas()
    xml = generar_xml(urls)
    return Response(xml, mimetype="application/xml")
