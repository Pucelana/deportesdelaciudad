from flask import Blueprint, render_template, request, redirect, url_for, jsonify, flash
from datetime import datetime
from collections import defaultdict
from collections import OrderedDict
from functools import cmp_to_key
from sqlalchemy.orm import sessionmaker
from app.extensions import db
from app.seo.schema import jsonld, obtener_partidos_schema, schema_breadcrumb_equipo, schema_partidos, schema_sports_team, schema_sports_competition
from ..models.historial import obtener_evolucion_puntos
from ..models.historial import Historial, Palmaress
from ..models.aliados import JornadaAliados, AliadosPartido, AliadosClub, PlayoffAliados, CopaAliados, SupercopaAliados, EurocupAliados, JornadaEurocup, TemporadaAliados, AliadosGrupo, AliadosGrupoEquipo, EurocupEquipo

aliados_route_bp = Blueprint('aliados_route_bp', __name__)

# LIGA BSR FUNDACIÓN ALIADOS
#Todo el proceso de calendario y clasificación del ALIADOS
# Ingresar los resultados de los partidos ALIADOS
@aliados_route_bp.route('/admin/crear_calendario_aliados', methods=['GET', 'POST'])
def ingresar_resultado_aliados():
    if request.method == 'POST':
        temporada_nombre = request.form['temporada']
        nombre_jornada = request.form['nombre']
        num_partidos = int(request.form['num_partidos'])       
        # Crear la jornada y añadirla a la sesión
        temporada = TemporadaAliados.query.filter_by(nombre=temporada_nombre).first()
        if not temporada:
            temporada = TemporadaAliados(nombre=temporada_nombre, activa=False)
            db.session.add(temporada)
            db.session.flush()
        # 2. crear jornada correcta
        jornada = JornadaAliados(
            nombre=nombre_jornada,
            temporada_id=temporada.id
        )
        db.session.add(jornada)
        db.session.flush()  # Esto nos da el ID antes del commit        
        # Recorrer los partidos y añadirlos a la base de datos
        for i in range(num_partidos):
            partido = AliadosPartido(
                jornada_id=jornada.id,
                fecha=request.form.get(f'fecha{i}'),
                hora=request.form.get(f'hora{i}'),
                local=request.form.get(f'local{i}'),
                resultadoA=request.form.get(f'resultadoA{i}'),
                resultadoB=request.form.get(f'resultadoB{i}'),
                visitante=request.form.get(f'visitante{i}'),
                orden=i
            )
            db.session.add(partido)
        # Confirmar todos los cambios en la base de datos
        db.session.commit()
        # Redirigir al calendario después de crear la jornada
        return redirect(url_for('aliados_route_bp.calendarios_aliados'))
    # Si es un GET, renderizamos el formulario de creación
    return render_template('admin/calendarios/calend_aliados.html')
# Ver calendario Aliados en Admin
@aliados_route_bp.route('/admin/calendario_aliados')
def calendarios_aliados():
    temporada = TemporadaAliados.query.filter_by(activa=True).first()
    if temporada:
        jornadas = JornadaAliados.query.filter_by(
        temporada_id=temporada.id
        ).order_by(JornadaAliados.id.asc()).all()
    else:
        jornadas = []
    # Ordenar los partidos por el campo `orden` en cada jornada
    for jornada in jornadas:
        jornada.partidos = db.session.query(AliadosPartido)\
            .filter_by(jornada_id=jornada.id)\
            .order_by(AliadosPartido.orden.asc())\
            .all()
    return render_template('admin/calendarios/calend_aliados.html', jornadas=jornadas)
# Modificar jornada
@aliados_route_bp.route('/modificar_jornada_aliados/<int:id>', methods=['GET', 'POST'])
def modificar_jornada_aliados(id):
    jornada = db.session.query(JornadaAliados).filter(JornadaAliados.id == id).first()
    if jornada:
        if request.method == 'POST':
            nombre_jornada = request.form['nombre']
            fecha1 = request.form['fecha1']
            num_partidos = int(request.form['num_partidos'])
            jornada.nombre = nombre_jornada  # Actualizar el nombre de la jornada        
            # Actualizar los partidos
            for i in range(num_partidos):
                partido_id = request.form[f'partido_id{i}']
                fecha = request.form[f'fecha{i}']
                hora = request.form[f'hora{i}']
                local = request.form[f'local{i}']
                resultadoA = request.form[f'resultadoA{i}']
                resultadoB = request.form[f'resultadoB{i}']
                visitante = request.form[f'visitante{i}']                
                # Obtener el partido correspondiente por ID
                partido = db.session.query(AliadosPartido).filter(AliadosPartido.id == partido_id).first()
                if partido:
                    partido.fecha = fecha
                    partido.hora = hora
                    partido.local = local
                    partido.resultadoA = resultadoA
                    partido.resultadoB = resultadoB
                    partido.visitante = visitante
                    orden = int(request.form.get(f'orden{i}', i))  # Usa 'i' como fallback
                    partido.orden = orden
            # Guardar cambios en la base de datos
            db.session.commit()
            return redirect(url_for('aliados_route_bp.calendarios_aliados'))        
    return render_template('admin/calendarios/calend_aliados.html', jornada=jornada)
# Eliminar jornada
@aliados_route_bp.route('/eliminar_jornada_aliados/<int:id>', methods=['GET','POST'])
def eliminar_jornada_aliados(id):
    # Obtener la jornada
    jornada = db.session.query(JornadaAliados).filter(JornadaAliados.id == id).first()   
    if jornada:
        # Eliminar los partidos asociados a la jornada
        db.session.query(AliadosPartido).filter(AliadosPartido.jornada_id == id).delete()
        # Eliminar la jornada
        db.session.delete(jornada)       
        # Confirmar los cambios en la base de datos
        db.session.commit()
    # Redirigir al calendario después de eliminar la jornada
    return redirect(url_for('aliados_route_bp.calendarios_aliados'))
# Obtener datos Aliados
def obtener_datos_aliados(nombre_temporada=None):
    if nombre_temporada is None:
        temporada = TemporadaAliados.query.filter_by(activa=True).first()
    else:
        temporada = TemporadaAliados.query.filter_by(nombre=nombre_temporada).first()
    if not temporada:
        return []
    jornadas_con_partidos = []
    for jornada in temporada.jornadas:
        partidos = (
            AliadosPartido.query
            .filter_by(jornada_id=jornada.id)
            .order_by(AliadosPartido.orden.asc())
            .all()
        )
        jornadas_con_partidos.append({
            'nombre': jornada.nombre,
            'fase': jornada.fase,
            'partidos': partidos
        })
    return jornadas_con_partidos
#Separar los partidos
def preparar_resultados_aliados(datos):
    """
    Separa los partidos de cada jornada según el grupo
    al que pertenecen los equipos.
    """

    # ============================================
    # OBTENER GRUPOS A Y B
    # ============================================

    grupo_a = AliadosGrupo.query.filter_by(
        nombre="A"
    ).first()

    grupo_b = AliadosGrupo.query.filter_by(
        nombre="B"
    ).first()

    equipos_a = set()
    equipos_b = set()

    if grupo_a:
        equipos_a = {
            equipo.equipo.strip()
            for equipo in grupo_a.equipos
        }

    if grupo_b:
        equipos_b = {
            equipo.equipo.strip()
            for equipo in grupo_b.equipos
        }

    # ============================================
    # PREPARAR JORNADAS
    # ============================================

    resultados = []

    for jornada in datos:

        partidos_a = []
        partidos_b = []
        partidos_otros = []

        for partido in jornada['partidos']:

            local = (partido.local or '').strip()
            visitante = (partido.visitante or '').strip()

            # ----------------------------
            # GRUPO A
            # ----------------------------

            if local in equipos_a and visitante in equipos_a:

                partidos_a.append(partido)

            # ----------------------------
            # GRUPO B
            # ----------------------------

            elif local in equipos_b and visitante in equipos_b:

                partidos_b.append(partido)

            # ----------------------------
            # OTROS
            # ----------------------------

            else:

                partidos_otros.append(partido)

        resultados.append({
            'nombre': jornada['nombre'],
            'partidos_a': partidos_a,
            'partidos_b': partidos_b,
            'partidos_otros': partidos_otros
        })

    return resultados
# Calendario Aliados
@aliados_route_bp.route('/equipos_basket/calendario_aliados')
def calendario_aliados():
    datos = obtener_datos_aliados()
    equipo_aliados = 'BSR Valladolid'
    tabla_partidos_aliados = {}
    # Iteramos sobre cada jornada y partido
    for jornada in datos:
        for partido in jornada['partidos']:
            equipo_local = partido.local
            equipo_visitante = partido.visitante
            resultado_local = partido.resultadoA
            resultado_visitante = partido.resultadoB                 
            # Verificamos si el Ponce está jugando
            if equipo_local == equipo_aliados or equipo_visitante == equipo_aliados:
                # Determinamos el equipo contrario y los resultados
                if equipo_local == equipo_aliados:
                    equipo_contrario = equipo_visitante
                    resultado_a = resultado_local
                    resultado_b = resultado_visitante
                    rol_aliados = 'C'
                else:
                    equipo_contrario = equipo_local
                    resultado_a = resultado_local
                    resultado_b = resultado_visitante
                    rol_aliados = 'F'                
                # Verificamos si el equipo contrario no está en la tabla
                if equipo_contrario not in tabla_partidos_aliados:
                    tabla_partidos_aliados[equipo_contrario] = {'jornadas': {}}                                       
                # Verificamos si es el primer o segundo enfrentamiento
                if 'primer_enfrentamiento' not in tabla_partidos_aliados[equipo_contrario]:
                    tabla_partidos_aliados[equipo_contrario]['primer_enfrentamiento'] = jornada['nombre']
                    tabla_partidos_aliados[equipo_contrario]['resultadoA'] = resultado_a
                    tabla_partidos_aliados[equipo_contrario]['resultadoB'] = resultado_b
                elif 'segundo_enfrentamiento' not in tabla_partidos_aliados[equipo_contrario]:
                    tabla_partidos_aliados[equipo_contrario]['segundo_enfrentamiento'] = jornada['nombre']
                    tabla_partidos_aliados[equipo_contrario]['resultadoAA'] = resultado_a
                    tabla_partidos_aliados[equipo_contrario]['resultadoBB'] = resultado_b                 
                # Agregamos la jornada y resultados
                if jornada['nombre'] not in tabla_partidos_aliados[equipo_contrario]['jornadas']:
                    tabla_partidos_aliados[equipo_contrario]['jornadas'][jornada['nombre']] = {
                        'resultadoA': resultado_a,
                        'resultadoB': resultado_b,
                        'rol_aliados': rol_aliados
                    }               
                # Asignamos los resultados según el rol del Aliados
                if equipo_local == equipo_contrario or equipo_visitante == equipo_contrario:
                    if not tabla_partidos_aliados[equipo_contrario]['jornadas'][jornada['nombre']]['resultadoA']:
                        tabla_partidos_aliados[equipo_contrario]['jornadas'][jornada['nombre']]['resultadoA'] = resultado_a
                        tabla_partidos_aliados[equipo_contrario]['jornadas'][jornada['nombre']]['resultadoB'] = resultado_b
                        tabla_partidos_aliados[equipo_contrario]['jornadas'][jornada['nombre']]['rol_aliados'] = rol_aliados
                    else:
                        tabla_partidos_aliados[equipo_contrario]['jornadas'][jornada['nombre']]['resultadoAA'] = resultado_a
                        tabla_partidos_aliados[equipo_contrario]['jornadas'][jornada['nombre']]['resultadoBB'] = resultado_b
                        tabla_partidos_aliados[equipo_contrario]['jornadas'][jornada['nombre']]['rol_aliados'] = rol_aliados
                else:
                    if not tabla_partidos_aliados[equipo_contrario]['jornadas'][jornada['nombre']]['resultadoAA']:
                        tabla_partidos_aliados[equipo_contrario]['jornadas'][jornada['nombre']]['resultadoAA'] = resultado_a
                        tabla_partidos_aliados[equipo_contrario]['jornadas'][jornada['nombre']]['resultadoBB'] = resultado_b
                        tabla_partidos_aliados[equipo_contrario]['jornadas'][jornada['nombre']]['rol_aliados'] = rol_aliados
                    else:
                        tabla_partidos_aliados[equipo_contrario]['jornadas'][jornada['nombre']]['resultadoAA'] = resultado_a
                        tabla_partidos_aliados[equipo_contrario]['jornadas'][jornada['nombre']]['resultadoBB'] = resultado_b
                        tabla_partidos_aliados[equipo_contrario]['jornadas'][jornada['nombre']]['rol_aliados'] = rol_aliados
    partidos_schema = obtener_partidos_schema(datos)                    
    return render_template('equipos_vall/calendario_aliados.html', 
                            tabla_partidos_aliados=tabla_partidos_aliados,
                            breadcrumb=jsonld(schema_breadcrumb_equipo("aliados")),
                            schema_team=jsonld(
                                schema_sports_team(
                                    "aliados",
                                    "https://deportesdelaciudad.es/equipos_basket/calendario_aliados"
                                )
                            ),
                            schema_competition=jsonld(
                                schema_sports_competition(
                                    "aliados",
                                    "https://deportesdelaciudad.es/equipos_basket/calendario_aliados"
                                )
                            ),
                            schema_eventos=jsonld(
                                schema_partidos(
                                    partidos_schema,
                                    "aliados",
                                    "https://deportesdelaciudad.es/equipos_basket/calendario_aliados"
                                )
                            )
    )
# Jornadas Alidos
@aliados_route_bp.route('/equipos_basket/resultados_aliados')
def resultados_aliados():
    datos = obtener_datos_aliados()
    nuevos_datos_aliados = [dato for dato in datos if dato]
    jornada_activa = None
    # Buscar primera jornada sin completar
    for i, jornada in enumerate(nuevos_datos_aliados):
        jornada_completa = all(
            p.resultadoA not in (None, "") and
            p.resultadoB not in (None, "")
            for p in jornada['partidos']
        )
        if not jornada_completa:
            jornada_activa = jornada['nombre']
            break
    # Si todas están completas mostrar la última
    if jornada_activa is None and nuevos_datos_aliados:
        jornada_activa = nuevos_datos_aliados[-1]['nombre']
    partidos_schema = obtener_partidos_schema(nuevos_datos_aliados)    
    return render_template(
        'equipos_vall/jornadas_aliados.html',
        nuevos_datos_aliados=nuevos_datos_aliados,
        jornada_activa=jornada_activa,
        breadcrumb=jsonld(schema_breadcrumb_equipo("aliados")),
                schema_team=jsonld(
                    schema_sports_team(
                        "aliados",
                        "https://deportesdelaciudad.es/equipos_basket/resultados_aliados"
                    )
                ),
                schema_competition=jsonld(
                    schema_sports_competition(
                        "aliados",
                        "https://deportesdelaciudad.es/equipos_basket/resultados_aliados"
                    )
                ),
                schema_eventos=jsonld(
                    schema_partidos(
                        partidos_schema,
                        "aliados",
                        "https://deportesdelaciudad.es/equipos_basket/resultados_aliados"
                    ) 
                )
    )
# Jornada 0 Aliados
@aliados_route_bp.route('/admin/jornada0_aliados', methods=['GET', 'POST'])
def jornada0_aliados():
    if request.method == 'POST':
        if 'equipo' in request.form:
            club = request.form['equipo']
            if club:
                nuevo_club = AliadosClub(nombre=club)
                db.session.add(nuevo_club)
                db.session.commit()
            return redirect(url_for('aliados_route_bp.jornada0_aliados'))
    clubs = AliadosClub.query.all()  # Obtener todos los clubes de PostgreSQL
    return render_template('admin/clubs/clubs_aliados.html', clubs=clubs)
# Eliminar clubs jornada 0
@aliados_route_bp.route('/eliminar_club_aliados/<int:club_id>', methods=['POST'])
def eliminar_club_aliados(club_id):
    club = AliadosClub.query.get(club_id)
    if club:
        db.session.delete(club)
        db.session.commit()
    return redirect(url_for('aliados_route_bp.jornada0_aliados'))
# Crear la clasificación Ponce
def generar_clasificacion_analisis_baloncesto_aliados(data):
    clasificacion = defaultdict(lambda: {
        'jugados': 0,
        'ganados': 0,
        'perdidos': 0,
        'favor': 0,
        'contra': 0,
        'diferencia_canastas': 0,
        'puntos': 0
    })

# GUARDAR ENFRENTAMIENTOS

    enfrentamientos = []

    for jornada in data:

        for partido in jornada['partidos']:

            equipo_local = partido.local
            equipo_visitante = partido.visitante

            resultado_local = partido.resultadoA
            resultado_visitante = partido.resultadoB

            # Saltar vacíos
            if (
                resultado_local is None
                or resultado_visitante is None
                or resultado_local == ''
                or resultado_visitante == ''
            ):
                continue

            try:

                resultado_local = int(resultado_local)
                resultado_visitante = int(resultado_visitante)

            except ValueError:
                continue

# CLASIFICACIÓN GENERAL

            if resultado_local > resultado_visitante:

                clasificacion[equipo_local]['puntos'] += 2
                clasificacion[equipo_local]['ganados'] += 1

                clasificacion[equipo_visitante]['puntos'] += 1
                clasificacion[equipo_visitante]['perdidos'] += 1

            else:

                clasificacion[equipo_visitante]['puntos'] += 2
                clasificacion[equipo_visitante]['ganados'] += 1

                clasificacion[equipo_local]['puntos'] += 1
                clasificacion[equipo_local]['perdidos'] += 1

            clasificacion[equipo_local]['jugados'] += 1
            clasificacion[equipo_visitante]['jugados'] += 1

            clasificacion[equipo_local]['favor'] += resultado_local
            clasificacion[equipo_local]['contra'] += resultado_visitante

            clasificacion[equipo_visitante]['favor'] += resultado_visitante
            clasificacion[equipo_visitante]['contra'] += resultado_local

            clasificacion[equipo_local]['diferencia_canastas'] += (
                resultado_local - resultado_visitante
            )

            clasificacion[equipo_visitante]['diferencia_canastas'] += (
                resultado_visitante - resultado_local
            )

# GUARDAR PARTIDO

            enfrentamientos.append({
                'local': equipo_local,
                'visitante': equipo_visitante,
                'puntos_local': resultado_local,
                'puntos_visitante': resultado_visitante
            })

    # =========================================================
    # MINI LIGA ENTRE EMPATADOS
    # =========================================================

    def clasificacion_particular(equipos_empatados):

        mini = defaultdict(lambda: {
            'victorias': 0,
            'derrotas': 0,
            'favor': 0,
            'contra': 0,
            'average': 0,
            'puntos': 0
        })

        for partido in enfrentamientos:

            local = partido['local']
            visitante = partido['visitante']

            if (
                local not in equipos_empatados
                or visitante not in equipos_empatados
            ):
                continue

            pl = partido['puntos_local']
            pv = partido['puntos_visitante']

            # FAVOR / CONTRA

            mini[local]['favor'] += pl
            mini[local]['contra'] += pv

            mini[visitante]['favor'] += pv
            mini[visitante]['contra'] += pl

            mini[local]['average'] += (pl - pv)
            mini[visitante]['average'] += (pv - pl)

            # VICTORIAS

            if pl > pv:

                mini[local]['victorias'] += 1
                mini[visitante]['derrotas'] += 1

                mini[local]['puntos'] += 2
                mini[visitante]['puntos'] += 1

            else:

                mini[visitante]['victorias'] += 1
                mini[local]['derrotas'] += 1

                mini[visitante]['puntos'] += 2
                mini[local]['puntos'] += 1

        return mini

    # =========================================================
    # COMPARADOR OFICIAL
    # =========================================================

    def comparar_equipos(a, b):

        nombre_a, datos_a = a
        nombre_b, datos_b = b

        # =========================================================
        # 1. PUNTOS GENERALES
        # =========================================================

        if datos_a['puntos'] != datos_b['puntos']:

            return datos_b['puntos'] - datos_a['puntos']

        # =========================================================
        # 2. EQUIPOS EMPATADOS
        # =========================================================

        equipos_empatados = []

        for equipo, datos in clasificacion.items():

            if datos['puntos'] == datos_a['puntos']:

                equipos_empatados.append(equipo)

        # =========================================================
        # 3. MINI LIGA
        # =========================================================

        if len(equipos_empatados) >= 2:

            mini = clasificacion_particular(equipos_empatados)

            mini_a = mini[nombre_a]
            mini_b = mini[nombre_b]

            # Puntos mini liga

            if mini_a['puntos'] != mini_b['puntos']:

                return mini_b['puntos'] - mini_a['puntos']

            # Average mini liga

            if mini_a['average'] != mini_b['average']:

                return mini_b['average'] - mini_a['average']

            # Favor mini liga

            if mini_a['favor'] != mini_b['favor']:

                return mini_b['favor'] - mini_a['favor']

        # =========================================================
        # 4. DIFERENCIA GENERAL
        # =========================================================

        if (
            datos_a['diferencia_canastas']
            != datos_b['diferencia_canastas']
        ):

            return (
                datos_b['diferencia_canastas']
                - datos_a['diferencia_canastas']
            )

        # =========================================================
        # 5. PUNTOS A FAVOR
        # =========================================================

        if datos_a['favor'] != datos_b['favor']:

            return datos_b['favor'] - datos_a['favor']

        return 0

    # =========================================================
    # ORDENAR
    # =========================================================

    equipos = list(clasificacion.items())

    equipos.sort(
        key=cmp_to_key(comparar_equipos)
    )

    # =========================================================
    # DEVOLVER
    # =========================================================

    return [
        {
            'equipo': equipo,
            'datos': datos
        }
        for equipo, datos in equipos
    ]  
# Ruta para mostrar la clasificación y análisis del UEMC
@aliados_route_bp.route('/equipos_basket/clasif_aliados')
def clasif_analisis_aliados():
    data = obtener_datos_aliados()
    # Genera la clasificación y análisis actual
    clasificacion_analisis_aliados = generar_clasificacion_analisis_baloncesto_aliados(data)    
    # Obtén los equipos desde la base de datos PostgreSQL
    clubs_aliados = AliadosClub.query.all()
    # Inicializa las estadísticas de los equipos que aún no están en la clasificación
    for club in clubs_aliados:
        if not any(
            equipo['equipo'] == club.nombre
            for equipo in clasificacion_analisis_aliados
        ):

            clasificacion_analisis_aliados.append({
                'equipo': club.nombre,
                'datos': {
                    'puntos': 0,
                    'jugados': 0,
                    'ganados': 0,
                    'empatados': 0,
                    'perdidos': 0,
                    'favor': 0,
                    'contra': 0,
                    'diferencia_goles': 0
                }
            })

    clasificacion_analisis_aliados.sort(
        key=lambda x: x['datos']['puntos'],
        reverse=True
    )
    return render_template('equipos_vall/clasif_aliados.html',
        clasificacion_analisis_aliados=clasificacion_analisis_aliados,
        breadcrumb=jsonld(schema_breadcrumb_equipo("aliados")),
                schema_team=jsonld(
                    schema_sports_team(
                        "aliados",
                        "https://deportesdelaciudad.es/equipos_basket/clasif_aliados"
                    )
                ),
                schema_competition=jsonld(
                    schema_sports_competition(
                        "aliados",
                        "https://deportesdelaciudad.es/equipos_basket/calendario_aliados"
                    )
                )
    )
# TEMPORADAS ATL VALLADOLID
@aliados_route_bp.route('/admin/temporadas_aliados')
def temporadas_aliados():
    temporadas = TemporadaAliados.query.order_by(
        TemporadaAliados.id.desc()
    ).all()
    return render_template(
        'admin/temporadas/temporada_aliados.html',
        temporadas=temporadas
    )
# ACTIVAR Y DESACTIVAR TEMPORADAS
@aliados_route_bp.route('/activar_temporada_aliados/<int:id>')
def activar_temporada_aliados(id):
    TemporadaAliados.query.update({"activa": False})
    temporada = TemporadaAliados.query.get_or_404(id)
    temporada.activa = True
    db.session.commit()
    return redirect(url_for('aliados_route_bp.temporadas_aliados')) 

#NUEVO FORMATO LIGA BSR VALLADOLID
# GRUPOS NUEVO FORMATO ALIADOS
@aliados_route_bp.route('/admin/grupos_aliados', methods=['GET'])
def grupos_aliados():
    grupos = (
        AliadosGrupo.query
        .order_by(
            AliadosGrupo.fase.asc(),
            AliadosGrupo.id.asc()
        )
        .all()
    )

    return render_template(
        'admin/clubs/clubs_aliados.html',
        grupos=grupos
    )
# Crear grupo
@aliados_route_bp.route('/admin/crear_grupo_aliados', methods=['POST'])
def crear_grupo_aliados():
    nombre = request.form.get('nombre')
    fase = request.form.get('fase')

    if not nombre or not fase:
        flash(
            'Debes indicar el grupo y la fase.',
            'warning'
        )

        return redirect(
            url_for(
                'aliados_route_bp.grupos_aliados'
            )
        )

    # Evitar grupos duplicados
    existe = AliadosGrupo.query.filter_by(
        nombre=nombre,
        fase=fase
    ).first()

    if existe:
        flash(
            'Ese grupo ya existe.',
            'warning'
        )

        return redirect(
            url_for(
                'aliados_route_bp.grupos_aliados'
            )
        )

    grupo = AliadosGrupo(
        nombre=nombre,
        fase=fase
    )

    db.session.add(grupo)
    db.session.commit()

    flash(
        f'Grupo {nombre} creado correctamente.',
        'success'
    )

    return redirect(
        url_for(
            'aliados_route_bp.grupos_aliados'
        )
    )    
#Añadir equipo al grupo
@aliados_route_bp.route('/admin/crear_equipo_grupo_aliados',methods=['POST'])
def crear_equipo_grupo_aliados():
    grupo_id = request.form.get('grupo_id')
    equipo = request.form.get('equipo', '').strip()

    if not grupo_id or not equipo:
        flash(
            'Debes indicar un equipo.',
            'warning'
        )

        return redirect(
            url_for(
                'aliados_route_bp.grupos_aliados'
            )
        )

    grupo = AliadosGrupo.query.get_or_404(grupo_id)

    # No permitir más de 8 equipos
    if len(grupo.equipos) >= 8:
        flash(
            'Este grupo ya tiene 8 equipos.',
            'warning'
        )

        return redirect(
            url_for(
                'aliados_route_bp.grupos_aliados'
            )
        )

    # Evitar que el mismo equipo esté dos veces en el grupo
    existe = AliadosGrupoEquipo.query.filter_by(
        grupo_id=grupo.id,
        equipo=equipo
    ).first()

    if existe:
        flash(
            'Ese equipo ya está en este grupo.',
            'warning'
        )

        return redirect(
            url_for(
                'aliados_route_bp.grupos_aliados'
            )
        )

    nuevo_equipo = AliadosGrupoEquipo(
        grupo_id=grupo.id,
        equipo=equipo
    )

    db.session.add(nuevo_equipo)
    db.session.commit()

    flash(
        f'{equipo} añadido al Grupo {grupo.nombre}.',
        'success'
    )

    return redirect(
        url_for(
            'aliados_route_bp.grupos_aliados'
        )
    )    
#Eliminar equipo
@aliados_route_bp.route( '/admin/eliminar_equipo_grupo_aliados/<int:id>', methods=['POST'])
def eliminar_equipo_grupo_aliados(id):
    equipo = AliadosGrupoEquipo.query.get_or_404(id)
    db.session.delete(equipo)
    db.session.commit()
    flash(
        'Equipo eliminado del grupo.',
        'success'
    )
    return redirect(url_for('aliados_route_bp.grupos_aliados')
    )
#Eliminar grupos
@aliados_route_bp.route('/admin/eliminar_grupo_aliados/<int:id>',methods=['POST'])
def eliminar_grupo_aliados(id):

    grupo = AliadosGrupo.query.get_or_404(id)

    db.session.delete(grupo)
    db.session.commit()

    flash(
        f'Grupo {grupo.nombre} eliminado correctamente.',
        'success'
    )

    return redirect(
        url_for(
            'aliados_route_bp.grupos_aliados'
        )
    )
#Ver clasificación público

@aliados_route_bp.route('/equipos_basket/clasifi_aliados')
def clasifi_analisis_aliados():
    # DATOS DE LA TEMPORADA ACTIVA
    data = obtener_datos_aliados()

    # OBTENER GRUPOS
    grupo_a = AliadosGrupo.query.filter_by(
        nombre="A",
        fase="Primera fase"
    ).first()

    grupo_b = AliadosGrupo.query.filter_by(
        nombre="B",
        fase="Primera fase"
    ).first()

    grupo_oro = AliadosGrupo.query.filter_by(
        nombre="Oro",
        fase="Segunda fase"
    ).first()

    grupo_plata = AliadosGrupo.query.filter_by(
        nombre="Plata",
        fase="Segunda fase"
    ).first()

    equipos_a = []
    equipos_b = []
    equipos_oro = []
    equipos_plata = []

    if grupo_a:
        equipos_a = [
            equipo.equipo
            for equipo in grupo_a.equipos
        ]

    if grupo_b:
        equipos_b = [
            equipo.equipo
            for equipo in grupo_b.equipos
        ]

    if grupo_oro:
        equipos_oro = [
            equipo.equipo
            for equipo in grupo_oro.equipos
        ]

    if grupo_plata:
        equipos_plata = [
            equipo.equipo
            for equipo in grupo_plata.equipos
        ]

    # GENERAR CLASIFICACIONES
    clasificacion_grupo_a = generar_clasificacion_grupo_aliados(
        data,
        equipos_a,
        fase="primera_fase"
    )

    clasificacion_grupo_b = generar_clasificacion_grupo_aliados(
        data,
        equipos_b,
        fase="primera_fase"
    )

    clasificacion_grupo_oro = generar_clasificacion_grupo_aliados(
        data,
        equipos_oro,
        fase="segunda_fase"
    )

    clasificacion_grupo_plata = generar_clasificacion_grupo_aliados(
        data,
        equipos_plata,
        fase="segunda_fase"
    )

    # PARTIDOS DEL PLAY-IN
    partidos_play_in = []

    for jornada in data:
        if jornada['fase'] == 'play_in':
            partidos_play_in.extend(jornada['partidos'])

    # RENDER
    return render_template(
        'equipos_vall/clasif_aliados.html',

        clasificacion_grupo_a=clasificacion_grupo_a,
        clasificacion_grupo_b=clasificacion_grupo_b,
        clasificacion_grupo_oro=clasificacion_grupo_oro,
        clasificacion_grupo_plata=clasificacion_grupo_plata,
        partidos_play_in=partidos_play_in,

        breadcrumb=jsonld(
            schema_breadcrumb_equipo("aliados")
        ),

        schema_team=jsonld(
            schema_sports_team(
                "aliados",
                "https://deportesdelaciudad.es/equipos_basket/clasifi_aliados"
            )
        ),

        schema_competition=jsonld(
            schema_sports_competition(
                "aliados",
                "https://deportesdelaciudad.es/equipos_basket/calendario_aliados"
            )
        )
    )

#Genera las clasificaciones    
def generar_clasificacion_grupo_aliados(data, equipos_grupo, fase=None):
    clasificacion = {}
    # CREAR LOS 8 EQUIPOS DEL GRUPO
    for equipo in equipos_grupo:
        clasificacion[equipo] = {
            'equipo': equipo,
            'jugados': 0,
            'ganados': 0,
            'perdidos': 0,
            'favor': 0,
            'contra': 0,
            'diferencia_canastas': 0,
            'puntos': 0
        }
    # RECORRER PARTIDOS
    for jornada in data:
        if fase is not None and jornada['fase'] != fase:
            continue
        for partido in jornada['partidos']:
            local = (partido.local or '').strip()
            visitante = (partido.visitante or '').strip()
            # Solo partidos entre equipos de ESTE grupo
            if local not in clasificacion:
                continue
            if visitante not in clasificacion:
                continue
            # Sin resultado todavía
            if partido.resultadoA in (None, ''):
                continue
            if partido.resultadoB in (None, ''):
                continue
            try:
                resultado_local = int(partido.resultadoA)
                resultado_visitante = int(partido.resultadoB)

            except (ValueError, TypeError):
                continue
            # ESTADÍSTICAS GENERALES
            clasificacion[local]['jugados'] += 1
            clasificacion[visitante]['jugados'] += 1

            clasificacion[local]['favor'] += resultado_local
            clasificacion[local]['contra'] += resultado_visitante

            clasificacion[visitante]['favor'] += resultado_visitante
            clasificacion[visitante]['contra'] += resultado_local

            diferencia = resultado_local - resultado_visitante

            clasificacion[local]['diferencia_canastas'] += diferencia
            clasificacion[visitante]['diferencia_canastas'] -= diferencia
            # RESULTADO
            if resultado_local > resultado_visitante:

                clasificacion[local]['ganados'] += 1
                clasificacion[local]['puntos'] += 2

                clasificacion[visitante]['perdidos'] += 1
                clasificacion[visitante]['puntos'] += 1

            elif resultado_visitante > resultado_local:

                clasificacion[visitante]['ganados'] += 1
                clasificacion[visitante]['puntos'] += 2

                clasificacion[local]['perdidos'] += 1
                clasificacion[local]['puntos'] += 1

            else:

                clasificacion[local]['puntos'] += 1
                clasificacion[visitante]['puntos'] += 1
    # ORDENAR CLASIFICACIÓN
    clasificacion_ordenada = sorted(
        clasificacion.values(),
        key=lambda x: (
            -x['puntos'],
            -x['diferencia_canastas'],
            -x['favor']
        )
    )
    return clasificacion_ordenada    
#Resultados Aliados
@aliados_route_bp.route('/equipos_basket/resultados2_aliados')
def resultados2_aliados():
    datos = obtener_datos_aliados()
    nuevos_datos_aliados = [
        dato for dato in datos if dato
    ]
    # JORNADA ACTIVA
    jornada_activa = None
    for jornada in nuevos_datos_aliados:
        jornada_completa = all(
            p.resultadoA not in (None, "") and
            p.resultadoB not in (None, "")
            for p in jornada['partidos']
        )
        if not jornada_completa:
            jornada_activa = jornada['nombre']
            break
    # Si todas están completas,
    # mostrar la última
    if jornada_activa is None and nuevos_datos_aliados:

        jornada_activa = nuevos_datos_aliados[-1]['nombre']
    # SEPARAR GRUPOS
    resultados_preparados = preparar_resultados_aliados(
        nuevos_datos_aliados
    )
    # SCHEMA
    partidos_schema = obtener_partidos_schema(
        nuevos_datos_aliados
    )
    return render_template(
        'equipos_vall/jornadas_aliados.html',
        nuevos_datos_aliados=nuevos_datos_aliados,
        resultados_aliados=resultados_preparados,
        jornada_activa=jornada_activa,
        breadcrumb=jsonld(
            schema_breadcrumb_equipo("aliados")
        ),
        schema_team=jsonld(
            schema_sports_team(
                "aliados",
                "https://deportesdelaciudad.es/equipos_basket/resultados2_aliados"
            )
        ),
        schema_competition=jsonld(
            schema_sports_competition(
                "aliados",
                "https://deportesdelaciudad.es/equipos_basket/resultados2_aliados"
            )
        ),
        schema_eventos=jsonld(
            schema_partidos(
                partidos_schema,
                "aliados",
                "https://deportesdelaciudad.es/equipos_basket/resultados2_aliados"
            )
        )
    )
# NUEVO FORMATO ALIADOS - CREAR JORNADAS GRUPOS A/B
@aliados_route_bp.route('/admin/crear_calendario_aliados_nuevo', methods=['GET', 'POST'])
def crear_calendario_aliados_nuevo():

    if request.method == 'POST':

        temporada_nombre = request.form['temporada']
        jornada_numero = request.form['jornada']
        fase = request.form['fase']

        # Siempre tendremos 8 partidos:
        # 1-4  -> Grupo A
        # 5-8  -> Grupo B
        if fase == 'play_in':
            num_partidos = 2
        else:
            num_partidos = 8

        # Buscar temporada
        temporada = TemporadaAliados.query.filter_by(
            nombre=temporada_nombre
        ).first()

        # Crear temporada si no existe
        if not temporada:
            temporada = TemporadaAliados(
                nombre=temporada_nombre,
                activa=False
            )
            db.session.add(temporada)
            db.session.flush()

        # Nombre de la jornada
        nombre_jornada = f"Jornada {jornada_numero}"

        # Crear jornada
        jornada = JornadaAliados(
            nombre=nombre_jornada,
            
            temporada_id=temporada.id,
            fase=fase
        )

        db.session.add(jornada)
        db.session.flush()

        # Crear los 8 partidos
        for i in range(num_partidos):

            partido = AliadosPartido(
                jornada_id=jornada.id,
                fecha=request.form.get(f'fecha{i}', ''),
                hora=request.form.get(f'hora{i}', ''),
                local=request.form.get(f'local{i}', ''),
                resultadoA=request.form.get(f'resultadoA{i}', ''),
                resultadoB=request.form.get(f'resultadoB{i}', ''),
                visitante=request.form.get(f'visitante{i}', ''),
                orden=i
            )

            db.session.add(partido)

        db.session.commit()

        return redirect(
            url_for('aliados_route_bp.calendarios_aliados')
        )

    return render_template(
        'admin/calendarios/calend_aliados_nuevo.html'
    )
#Calendario Nuevo Admin
@aliados_route_bp.route('/admin/calendario_aliados_nuevo')
def calendarios_aliados_nuevo():

    temporada = TemporadaAliados.query.filter_by(
        activa=True
    ).first()

    if temporada:

        jornadas = (
            JornadaAliados.query
            .filter_by(temporada_id=temporada.id)
            .filter(
                JornadaAliados.nombre.like("Jornada % - %")
            )
            .order_by(JornadaAliados.id.asc())
            .all()
        )

    else:

        jornadas = []

    for jornada in jornadas:

        jornada.partidos = (
            db.session.query(AliadosPartido)
            .filter_by(jornada_id=jornada.id)
            .order_by(AliadosPartido.orden.asc())
            .all()
        )

    return render_template(
        'admin/calendarios/calend_aliados_nuevo.html',
        jornadas=jornadas
    )    
#Calendario Individual
@aliados_route_bp.route('/equipos_basket/calendario_aliados_nuevo')
def calendario_aliados_nuevo():

    datos = obtener_datos_aliados()

    equipo_aliados = 'BSR Valladolid'

    tabla_partidos_aliados = []

    for jornada in datos:

        nombre_jornada = jornada['nombre']
        fase = jornada['fase']
        if fase not in ('primera_fase', 'segunda_fase'):
            continue
        # Obtener número de jornada
        try:
            numero_jornada = int(
                nombre_jornada.replace('Jornada', '').strip()
            )
        except (ValueError, AttributeError):
            continue

        # -----------------------------------------
        # DETERMINAR FASE
        # -----------------------------------------

        if numero_jornada <= 7:
            fase = 'fase1'
        else:
            fase = 'fase2'

        for partido in jornada['partidos']:

            equipo_local = partido.local
            equipo_visitante = partido.visitante

            # -----------------------------------------
            # SOLO PARTIDOS DEL BSR VALLADOLID
            # -----------------------------------------

            if (
                equipo_local != equipo_aliados
                and equipo_visitante != equipo_aliados
            ):
                continue

            # -----------------------------------------
            # PARTIDO DESDE EL PUNTO DE VISTA DEL BSR
            # -----------------------------------------

            if equipo_local == equipo_aliados:

                equipo_contrario = equipo_visitante

                resultado_aliados = partido.resultadoA
                resultado_contrario = partido.resultadoB

                rol_aliados = 'C'

            else:

                equipo_contrario = equipo_local

                resultado_aliados = partido.resultadoB
                resultado_contrario = partido.resultadoA

                rol_aliados = 'F'

            # -----------------------------------------
            # GUARDAR EL ENFRENTAMIENTO
            #
            # NO AGRUPAMOS POR EQUIPO.
            #
            # Esto es importante:
            #
            # Fase 1:
            # Econy -> Jornada 2
            #
            # Fase 2:
            # Econy -> Jornada 9
            #
            # Son DOS enfrentamientos independientes.
            # -----------------------------------------

            tabla_partidos_aliados.append({

                'equipo': equipo_contrario,

                'jornada': nombre_jornada,

                'numero_jornada': numero_jornada,

                'fase': fase,

                'resultado_aliados': resultado_aliados,

                'resultado_contrario': resultado_contrario,

                'rol_aliados': rol_aliados

            })

    # -----------------------------------------
    # ORDENAR POR JORNADA
    # -----------------------------------------

    tabla_partidos_aliados.sort(
        key=lambda x: x['numero_jornada']
    )

    # -----------------------------------------
    # SCHEMA
    # -----------------------------------------

    partidos_schema = obtener_partidos_schema(datos)

    return render_template(
        'equipos_vall/calendario_aliados.html',

        tabla_partidos_aliados=tabla_partidos_aliados,

        breadcrumb=jsonld(
            schema_breadcrumb_equipo("aliados")
        ),

        schema_team=jsonld(
            schema_sports_team(
                "aliados",
                "https://deportesdelaciudad.es/equipos_basket/calendario_aliados_nuevo"
            )
        ),

        schema_competition=jsonld(
            schema_sports_competition(
                "aliados",
                "https://deportesdelaciudad.es/equipos_basket/calendario_aliados_nuevo"
            )
        ),

        schema_eventos=jsonld(
            schema_partidos(
                partidos_schema,
                "aliados",
                "https://deportesdelaciudad.es/equipos_basket/calendario_aliados_nuevo"
            )
        )
    )

# HISTORIAL BSR VALLADOLID
# Creación del historial de temporadas del BSR Valladolid
@aliados_route_bp.route("/admin/crear_historial_aliados", methods=["GET", "POST"])
def crear_historial_aliados():
    if request.method == "POST":
        historial = Historial(
            deporte="baloncesto",
            equipo="BSR Valladolid",
            temporada=request.form.get("temporada"),
            liga=request.form.get("liga"),
            puntos=request.form.get("puntos"),
            puesto=request.form.get("puesto"),
            playoff=request.form.get("playoff"),
            copa=request.form.get("copa"),
            europa=request.form.get("europa"),
            titulos=request.form.get("titulos"),
            siguiente_temporada=request.form.get("siguiente_temporada"),
            observaciones=request.form.get("observaciones"),
        )
        db.session.add(historial)
        db.session.commit()
        return redirect(url_for("aliados_route_bp.crear_historial_aliados"))
    historial = (Historial.query.filter_by(
        deporte="baloncesto",
        equipo="BSR Valladolid"
    ).order_by(Historial.temporada.desc()).all()
                 )
    temporadas = TemporadaAliados.query.order_by(
        TemporadaAliados.nombre.desc()
    ).all()
    return render_template(
        "admin/historial/historial.html",
        historial=historial,
        temporadas=temporadas,
        deporte="baloncesto",
        equipo="BSR Valladolid",
        crear_url="aliados_route_bp.crear_historial_aliados",
        modificar_url="aliados_route_bp.modificar_historial_aliados",
        eliminar_url="aliados_route_bp.eliminar_historial_aliados"
    )
@aliados_route_bp.route("/admin/eliminar_historial_aliados/<int:id>", methods=["POST"])
def eliminar_historial_aliados(id):
    historial = Historial.query.get_or_404(id)
    db.session.delete(historial)
    db.session.commit()
    return redirect(url_for("aliados_route_bp.crear_historial_aliados"))
# Modificar historial de temporadas del BSR Valladolid
@aliados_route_bp.route("/admin/modificar_historial_aliados/<int:id>", methods=["POST"])
def modificar_historial_aliados(id):
    historial = Historial.query.get_or_404(id)
    historial.temporada = request.form.get("temporada")
    historial.liga = request.form.get("liga")
    historial.puntos = request.form.get("puntos")
    historial.puesto = request.form.get("puesto")
    historial.playoff = request.form.get("playoff")
    historial.copa = request.form.get("copa")
    historial.europa = request.form.get("europa")
    historial.siguiente_temporada = request.form.get("siguiente_temporada")
    historial.titulos = request.form.get("titulos")
    historial.observaciones = request.form.get("observaciones")
    db.session.commit()
    return redirect(url_for("aliados_route_bp.crear_historial_aliados"))
# Ver Historial de temporadas del BSR Valladolid en la página principal
@aliados_route_bp.route("/aliados/historial")
def historial_aliados():
    historial = (Historial.query.filter_by(
        deporte="baloncesto",
        equipo="BSR Valladolid"
    ).order_by(Historial.temporada.desc()).all())
    # GRÁFICO TEMPORADAS
    labels_temporadas = [h.temporada for h in historial]
    puntos_temporadas = [h.puntos for h in historial]
    # GRÁFICO JORNADAS
    temporadas = TemporadaAliados.query.order_by(TemporadaAliados.id).all()
    datasets_jornadas = []
    colores = [
        "#672e8d",
        "#FFD700",
        "#00BFFF",
        "#32CD32",
        "#FF4500",
        "#FF1493",
        "#FF6A00",
        "#20B2AA",
    ]
    titulos = (Palmaress.query.filter_by(
            deporte="baloncesto",
            equipo="BSR Valladolid"
        ).order_by(Palmaress.orden.asc(),Palmaress.temporada.desc()).all())
    palmares = OrderedDict()
    for titulo in titulos:
        if titulo.competicion not in palmares:
            palmares[titulo.competicion] = []
        palmares[titulo.competicion].append(titulo)
    
    labels_jornadas = []
    
    for i, temporada in enumerate(temporadas):
        jornadas = (
            JornadaAliados.query.filter_by(temporada_id=temporada.id)
            .order_by(JornadaAliados.id)
            .all()
        )
        if not jornadas:
            continue
        
        labels, puntos = obtener_evolucion_puntos(
            jornadas, "BSR Valladolid", generar_clasificacion_analisis_baloncesto_aliados,"ganados"
        )
        labels_jornadas = labels
        datasets_jornadas.append(
            {
                "label": temporada.nombre,
                "data": puntos,
                "borderColor": colores[i % len(colores)],
                "backgroundColor": colores[i % len(colores)],
                "borderWidth": 3,
                "pointRadius": 4,
                "pointHoverRadius": 7,
                "fill": False,
                "tension": 0.3,
            }
        )
    return render_template(
        "historia/historia_aliados.html",
        historial=historial,
        labels_temporadas=labels_temporadas,
        puntos_temporadas=puntos_temporadas,
        labels_jornadas=labels_jornadas,
        datasets_jornadas=datasets_jornadas,
        palmares=palmares,
        deporte="baloncesto",
        equipo="BSR Valladolid",
        breadcrumb=jsonld(schema_breadcrumb_equipo("aliados")),
                schema_team=jsonld(
                    schema_sports_team(
                        "aliados",
                        "https://deportesdelaciudad.es/aliados/historial"
                    )
                ),
                schema_competition=jsonld(
                    schema_sports_competition(
                        "aliados",
                        "https://deportesdelaciudad.es/equipos_basket/calendario_aliados"
                    )
                )
    )

# PALMARES BSR VALLADOLID
# Crear Palmares del BSR Valladolid
@aliados_route_bp.route("/admin/crear_palmares_aliados", methods=["GET", "POST"])
def crear_palmares_aliados():
    if request.method == "POST":
        titulo = Palmaress(
            deporte="baloncesto",
            equipo="BSR Valladolid",
            temporada=request.form.get("temporada"),
            competicion=request.form.get("competicion"),
            imagen=request.form.get("imagen"),
            orden=int(request.form.get("orden", 0))
        )
        db.session.add(titulo)
        db.session.commit()
        return redirect(url_for("aliados_route_bp.crear_palmares_aliados"))
    palmares = (
        Palmaress.query.filter_by(
            deporte="baloncesto",
            equipo="BSR Valladolid"
        )
        .order_by(Palmaress.orden.asc(),Palmaress.temporada.desc())
        .all()
    )
    return render_template(
        "admin/historial/palmares.html",
        palmares=palmares,
        deporte="baloncesto",
        equipo="BSR Valladolid",
        crear_url="aliados_route_bp.crear_palmares_aliados",
        modificar_url="aliados_route_bp.modificar_palmares_aliados",
        eliminar_url="aliados_route_bp.eliminar_palmares_aliados",
    )
# Modificar Palmares del BSR Valladolid
@aliados_route_bp.route("/admin/modificar_palmares_aliados/<int:id>", methods=["POST"])
def modificar_palmares_aliados(id):
    titulo = Palmaress.query.get_or_404(id)
    titulo.temporada_id = request.form.get("temporada_id")
    titulo.competicion = request.form.get("competicion")
    titulo.imagen = request.form.get("imagen")
    titulo.orden = request.form.get("orden")
    db.session.commit()
    return redirect(url_for("aliados_route_bp.crear_palmares_aliados"))
# Eliminar Palmares del BSR Valladolid
@aliados_route_bp.route("/admin/eliminar_palmares_aliados/<int:id>", methods=["POST"])
def eliminar_palmares_aliados(id):
    titulo = Palmaress.query.get_or_404(id)
    db.session.delete(titulo)
    db.session.commit()
    return redirect(url_for("aliados_route_bp.crear_palmares_aliados"))  

# PLAYOFF ALIADOS
# Crear formulario para los playoff
@aliados_route_bp.route('/admin/crear_playoff_aliados', methods=['GET', 'POST'])
def crear_playoff_aliados():
    if request.method == 'POST':
        eliminatoria = request.form.get('eliminatoria')       
        max_partidos = {
            'semifinales': 2,
            '3º y 4º': 1,
            'final': 1
        }.get(eliminatoria, 0)
        num_partidos_str = request.form.get('num_partidos', '0').strip()
        num_partidos = int(num_partidos_str) if num_partidos_str else 0
        if num_partidos < 0 or num_partidos > max_partidos:
            return "Número de partidos no válido"
        for i in range(num_partidos):
            partido = PlayoffAliados(
                eliminatoria = eliminatoria,
                fecha = request.form.get(f'fecha{i}', ''),
                hora = request.form.get(f'hora{i}', ''),
                local = request.form.get(f'local{i}', ''),
                resultadoA = request.form.get(f'resultadoA{i}', ''),
                resultadoB = request.form.get(f'resultadoB{i}', ''),
                visitante = request.form.get(f'visitante{i}', '')
            )
            db.session.add(partido)
        db.session.commit()
        return redirect(url_for('aliados_route_bp.ver_playoff_aliados'))
    return render_template('admin/playoffs/playoff_aliados.html')
# Ver encuentros playoff en Admin
@aliados_route_bp.route('/admin/playoff_aliados/')
def ver_playoff_aliados():
    eliminatorias = ['semifinales', '3º y 4º' ,'final']
    datos_eliminatorias = {}
    for eliminatoria in eliminatorias:
        partidos = PlayoffAliados.query.filter_by(eliminatoria=eliminatoria).order_by(PlayoffAliados.orden).all()
        datos_eliminatorias[eliminatoria] = partidos
    return render_template('admin/playoffs/playoff_aliados.html', datos_eliminatorias=datos_eliminatorias)
# Modificar los partidos de los playoff
@aliados_route_bp.route('/modificar_playoff_aliados/<string:eliminatoria>', methods=['GET', 'POST'])
def modificar_playoff_aliados(eliminatoria):
    if request.method == 'POST':
        num_partidos = int(request.form.get('num_partidos', 0))
        for i in range(num_partidos):
            partido_id = request.form.get(f'partido_id{i}')
            if not partido_id:
                continue
            partido_obj = PlayoffAliados.query.get(int(partido_id))
            if not partido_obj:
                continue
            partido_obj.fecha = request.form.get(f'fecha{i}', '')
            partido_obj.hora = request.form.get(f'hora{i}', '')
            partido_obj.local = request.form.get(f'local{i}', '')
            partido_obj.resultadoA = request.form.get(f'resultadoA{i}', '')
            partido_obj.resultadoB = request.form.get(f'resultadoB{i}', '')
            partido_obj.visitante = request.form.get(f'visitante{i}', '')
            partido_obj.orden = i
        # Commit para guardar los cambios
        db.session.commit()
        flash('Playoff actualizado correctamente', 'success')
        return redirect(url_for('aliados_route_bp.ver_playoff_aliados'))
    # Si el método es GET, retorna el flujo habitual (en este caso no es necesario cambiarlo)
    return redirect(url_for('aliados_route_bp.ver_playoff_aliados'))
# Eliminar los partidos de los playoff
@aliados_route_bp.route('/eliminar_playoff_aliados/<string:eliminatoria>', methods=['POST'])
def eliminar_playoff_aliados(eliminatoria):
    partidos = PlayoffAliados.query.filter_by(eliminatoria=eliminatoria).all()
    for partido in partidos:
        db.session.delete(partido)
    db.session.commit()
    flash(f'Eliminatoria {eliminatoria} eliminada correctamente', 'success')
    return redirect(url_for('aliados_route_bp.ver_playoff_aliados'))
# Mostrar los playoffs del Aliados
@aliados_route_bp.route('/playoffs_aliados/')
def playoffs_aliados():
    eliminatorias = ['semifinales', '3º y 4º' ,'final']
    datos_playoff = {}
    for eliminatoria in eliminatorias:
        partidos = PlayoffAliados.query.filter_by(eliminatoria=eliminatoria).all()
        datos_playoff[eliminatoria] = partidos   
    partidos_schema = obtener_partidos_schema(datos_playoff)    
    return render_template('playoff/aliados_playoff.html', 
                            datos_playoff=datos_playoff,
                            breadcrumb=jsonld(schema_breadcrumb_equipo("aliados")),
                            schema_team=jsonld(
                                schema_sports_team(
                                    "aliados",
                                    "https://deportesdelaciudad.es/playoffs_aliados/"
                                )
                            ),
                            schema_competition=jsonld(
                                schema_sports_competition(
                                    "aliados",
                                    "https://deportesdelaciudad.es/playoffs_aliados"
                                )
                            ),
                            schema_eventos=jsonld(
                                schema_partidos(
                                    partidos_schema,
                                    "aliados",
                                    "https://deportesdelaciudad.es/playoffs_aliados"
                                )
                            )
        )

# COPA ALIADOS
# Crear formulario para la copa
@aliados_route_bp.route('/admin/crear_copa_aliados', methods=['GET', 'POST'])
def crear_copa_aliados():
    if request.method == 'POST':
        eliminatoria = request.form.get('eliminatoria')       
        max_partidos = {
            'cuartos': 4,
            'semifinales': 2,
            'final': 1
        }.get(eliminatoria, 0)
        num_partidos_str = request.form.get('num_partidos', '0').strip()
        num_partidos = int(num_partidos_str) if num_partidos_str else 0
        if num_partidos < 0 or num_partidos > max_partidos:
            return "Número de partidos no válido"
        for i in range(num_partidos):
            partido = CopaAliados(
                eliminatoria = eliminatoria,
                fecha = request.form.get(f'fecha{i}', ''),
                hora = request.form.get(f'hora{i}', ''),
                local = request.form.get(f'local{i}', ''),
                resultadoA = request.form.get(f'resultadoA{i}', ''),
                resultadoB = request.form.get(f'resultadoB{i}', ''),
                visitante = request.form.get(f'visitante{i}', '')
            )
            db.session.add(partido)
        db.session.commit()
        return redirect(url_for('aliados_route_bp.ver_copa_aliados'))
    return render_template('admin/copa/copa_aliados.html')
# Ver encuentros copa en Admin
@aliados_route_bp.route('/admin/copa_aliados/')
def ver_copa_aliados():
    eliminatorias = ['cuartos', 'semifinales', 'eliminados' , 'final']
    datos_eliminatorias = {}
    for eliminatoria in eliminatorias:
        partidos = CopaAliados.query.filter_by(eliminatoria=eliminatoria).order_by(CopaAliados.orden).all()
        datos_eliminatorias[eliminatoria] = partidos
    return render_template('admin/copa/copa_aliados.html', datos_eliminatorias=datos_eliminatorias)
# Modificar los partidos de la copa
@aliados_route_bp.route('/modificar_copa_aliados/<string:eliminatoria>', methods=['GET', 'POST'])
def modificar_copa_aliados(eliminatoria):
    if request.method == 'POST':
        num_partidos = int(request.form.get('num_partidos', 0))
        for i in range(num_partidos):
            partido_id = request.form.get(f'partido_id{i}')
            if not partido_id:
                continue
            partido_obj = CopaAliados.query.get(int(partido_id))
            if not partido_obj:
                continue
            partido_obj.fecha = request.form.get(f'fecha{i}', '')
            partido_obj.hora = request.form.get(f'hora{i}', '')
            partido_obj.local = request.form.get(f'local{i}', '')
            partido_obj.resultadoA = request.form.get(f'resultadoA{i}', '')
            partido_obj.resultadoB = request.form.get(f'resultadoB{i}', '')
            partido_obj.visitante = request.form.get(f'visitante{i}', '')
            partido_obj.orden = i
        # Commit para guardar los cambios
        db.session.commit()
        flash('Copa actualizado correctamente', 'success')
        return redirect(url_for('aliados_route_bp.ver_copa_aliados'))
    # Si el método es GET, retorna el flujo habitual (en este caso no es necesario cambiarlo)
    return redirect(url_for('aliados_route_bp.ver_copa_aliados'))
# Eliminar los partidos de la copa
@aliados_route_bp.route('/eliminar_copa_aliados/<string:eliminatoria>', methods=['POST'])
def eliminar_copa_aliados(eliminatoria):
    partidos = CopaAliados.query.filter_by(eliminatoria=eliminatoria).all()
    for partido in partidos:
        db.session.delete(partido)
    db.session.commit()
    flash(f'Eliminatoria {eliminatoria} eliminada correctamente', 'success')
    return redirect(url_for('aliados_route_bp.ver_copa_aliados'))
# Mostrar la copa del Aliados
@aliados_route_bp.route('/copas_aliados/')
def copas_aliados():
    eliminatorias = ['cuartos', 'semifinales' ,'final']
    datos_copa = {}
    for eliminatoria in eliminatorias:
        partidos = CopaAliados.query.filter_by(eliminatoria=eliminatoria).all()
        datos_copa[eliminatoria] = partidos  
    partidos_schema = obtener_partidos_schema(datos_copa)     
    return render_template('copas/aliados_copa.html', 
                            datos_copa=datos_copa,
                            breadcrumb=jsonld(schema_breadcrumb_equipo("aliados")),
                            schema_team=jsonld(
                                schema_sports_team(
                                    "aliados",
                                    "https://deportesdelaciudad.es/copas_aliados/"
                                )
                            ),
                            schema_competition=jsonld(
                                schema_sports_competition(
                                    "aliados",
                                    "https://deportesdelaciudad.es/copas_aliados/"
                                )
                            ),
                            schema_eventos=jsonld(
                                schema_partidos(
                                    partidos_schema,
                                    "aliados",
                                    "https://deportesdelaciudad.es/copas_aliados/"
                                )
                            )
    )

# SUPERCOPA ALIADOS
# Crear formulario para la supercopa
@aliados_route_bp.route('/admin/crear_supercopa_aliados', methods=['GET', 'POST'])
def crear_supercopa_aliados():
    if request.method == 'POST':
        eliminatoria = request.form.get('eliminatoria')       
        max_partidos = {
            'semifinales': 2,
            'final': 1
        }.get(eliminatoria, 0)
        num_partidos_str = request.form.get('num_partidos', '0').strip()
        num_partidos = int(num_partidos_str) if num_partidos_str else 0
        if num_partidos < 0 or num_partidos > max_partidos:
            return "Número de partidos no válido"
        for i in range(num_partidos):
            partido = SupercopaAliados(
                eliminatoria = eliminatoria,
                fecha = request.form.get(f'fecha{i}', ''),
                hora = request.form.get(f'hora{i}', ''),
                local = request.form.get(f'local{i}', ''),
                resultadoA = request.form.get(f'resultadoA{i}', ''),
                resultadoB = request.form.get(f'resultadoB{i}', ''),
                visitante = request.form.get(f'visitante{i}', '')
            )
            db.session.add(partido)
        db.session.commit()
        return redirect(url_for('aliados_route_bp.ver_supercopa_aliados'))
    return render_template('admin/supercopa/supercopa_aliados.html')
# Ver encuentros supercopa en Admin
@aliados_route_bp.route('/admin/supercopa_aliados/')
def ver_supercopa_aliados():
    eliminatorias = ['semifinales', 'final']
    datos_eliminatorias = {}
    for eliminatoria in eliminatorias:
        partidos = SupercopaAliados.query.filter_by(eliminatoria=eliminatoria).order_by(SupercopaAliados.orden).all()
        datos_eliminatorias[eliminatoria] = partidos
    return render_template('admin/supercopa/supercopa_aliados.html', datos_eliminatorias=datos_eliminatorias)
# Modificar los partidos de la supercopa
@aliados_route_bp.route('/modificar_supercopa_aliados/<string:eliminatoria>', methods=['GET', 'POST'])
def modificar_supercopa_aliados(eliminatoria):
    if request.method == 'POST':
        num_partidos = int(request.form.get('num_partidos', 0))
        for i in range(num_partidos):
            partido_id = request.form.get(f'partido_id{i}')
            if not partido_id:
                continue
            partido_obj = SupercopaAliados.query.get(int(partido_id))
            if not partido_obj:
                continue
            partido_obj.fecha = request.form.get(f'fecha{i}', '')
            partido_obj.hora = request.form.get(f'hora{i}', '')
            partido_obj.local = request.form.get(f'local{i}', '')
            partido_obj.resultadoA = request.form.get(f'resultadoA{i}', '')
            partido_obj.resultadoB = request.form.get(f'resultadoB{i}', '')
            partido_obj.visitante = request.form.get(f'visitante{i}', '')
            partido_obj.orden = i
        # Commit para guardar los cambios
        db.session.commit()
        flash('Supercopa actualizado correctamente', 'success')
        return redirect(url_for('aliados_route_bp.ver_supercopa_aliados'))
    # Si el método es GET, retorna el flujo habitual (en este caso no es necesario cambiarlo)
    return redirect(url_for('aliados_route_bp.ver_supercopa_aliados'))
# Eliminar los partidos de la copa
@aliados_route_bp.route('/eliminar_supercopa_aliados/<string:eliminatoria>', methods=['POST'])
def eliminar_supercopa_aliados(eliminatoria):
    partidos = SupercopaAliados.query.filter_by(eliminatoria=eliminatoria).all()
    for partido in partidos:
        db.session.delete(partido)
    db.session.commit()
    flash(f'Eliminatoria {eliminatoria} eliminada correctamente', 'success')
    return redirect(url_for('aliados_route_bp.ver_supercopa_aliados'))
# Mostrar la supercopa del Aliados
@aliados_route_bp.route('/supercopas_aliados/')
def supercopas_aliados():
    eliminatorias = ['semifinales', 'final']
    datos_supercopa = {}
    for eliminatoria in eliminatorias:
        partidos = SupercopaAliados.query.filter_by(eliminatoria=eliminatoria).all()
        datos_supercopa[eliminatoria] = partidos   
    partidos_schema = obtener_partidos_schema(datos_supercopa)    
    return render_template('supercopas/aliados_supercopa.html', 
                        datos_supercopa=datos_supercopa,
                        breadcrumb=jsonld(schema_breadcrumb_equipo("aliados")),
                        schema_team=jsonld(
                            schema_sports_team(
                                "aliados",
                                "https://deportesdelaciudad.es/supercopas_aliados/"
                            )
                        ),
                        schema_competition=jsonld(
                            schema_sports_competition(
                                "aliados",
                                "https://deportesdelaciudad.es/supercopas_aliados/"
                            )
                        ),
                        schema_eventos=jsonld(
                            schema_partidos(
                                partidos_schema,
                                "aliados",
                                "https://deportesdelaciudad.es/supercopas_aliados/"
                            )
                        )
    )      

# EUROCUP ALIADOS

@aliados_route_bp.route('/admin/crear_eurocup_aliados', methods=['GET', 'POST'])
def crear_eurocup_aliados():
    if request.method == 'POST':
        encuentros = request.form.get('encuentros')
        print(f"Encuentros: {encuentros}")
        num_partidos = int(request.form.get('num_partidos', 0))     
        for i in range(num_partidos):
            fecha = request.form.get(f'fecha{i}')
            hora = request.form.get(f'hora{i}')
            local = request.form.get(f'local{i}')
            resultadoA = request.form.get(f'resultadoA{i}')
            resultadoB = request.form.get(f'resultadoB{i}')
            visitante = request.form.get(f'visitante{i}')  
            # Crear una nueva instancia de EurocupAliados con los datos recibidos           
            nuevo_partido = EurocupAliados(
                encuentros=encuentros,
                fecha=fecha or '',
                hora=hora or '',
                local=local or '',
                resultadoA=resultadoA or '',
                resultadoB=resultadoB or '',
                visitante=visitante or ''
            )
            # Agregar la instancia a la sesión y hacer commit
            db.session.add(nuevo_partido)       
        # Confirmar los cambios en la base de datos
        db.session.commit()       
        # Redirigir a la página para ver la Copa UEMC
        return redirect(url_for('aliados_route_bp.ver_eurocup_aliados'))
    # Renderizar el formulario para crear la copa UEMC
    return render_template('admin/europa/eurocup_aliados.html')
# Ver y administrar los equipos de la Eurocup Aliados
@aliados_route_bp.route('/admin/equipos_eurocup_aliados', methods=['GET', 'POST'])
def administrar_equipos_eurocup_aliados():
    if request.method == 'POST':
        nombre_equipo = request.form.get('equipo', '').strip()

        if nombre_equipo:
            existente = EurocupEquipo.query.filter_by(
                equipo=nombre_equipo
            ).first()

            if not existente:
                nuevo_equipo = EurocupEquipo(equipo=nombre_equipo)
                db.session.add(nuevo_equipo)
                db.session.commit()

        return redirect(url_for(
            'aliados_route_bp.ver_eurocup_aliados'
        ))
    equipos = EurocupEquipo.query.order_by(
        EurocupEquipo.equipo.asc()
    ).all()

    return render_template(
        'admin/europa/eurocup_aliados.html',
        equipos=equipos
    )

# Eliminar un equipo de la Eurocup Aliados
@aliados_route_bp.route('/admin/eliminar_equipo_eurocup_aliados/<int:id>',methods=['POST'])
def eliminar_equipo_eurocup_aliados(id):
    equipo = EurocupEquipo.query.get_or_404(id)

    db.session.delete(equipo)
    db.session.commit()

    return redirect(url_for(
        'aliados_route_bp.ver_eurocup_aliados'
    ))
# Ver la Eurocup Aliados en Admin (crear/editar partidos)
@aliados_route_bp.route('/admin/eurocup_aliados/')
def ver_eurocup_aliados():
    # Definimos todas las jornadas de la fase regular
    jornadas = ['dia_1', 'dia_2', 'dia_3', 'dia_4']
    # Y las fases de eliminatorias
    fases_eliminatorias = ['partido1', 'partido2', 'partido3', '7º-8º', '5º-6º', 'semifinales', '3º-4º' , 'final']
    # Diccionario para la fase regular
    datos_jornadas = {j: EurocupAliados.query.filter_by(encuentros=j).order_by(EurocupAliados.id).all() for j in jornadas}
    # Diccionario para eliminatorias
    datos_eliminatorias = {f: EurocupAliados.query.filter_by(encuentros=f).order_by(EurocupAliados.id).all() for f in fases_eliminatorias}
    equipos = EurocupEquipo.query.order_by(
        EurocupEquipo.equipo.asc()).all()
    return render_template('admin/europa/eurocup_aliados.html',datos_jornadas=datos_jornadas, datos_eliminatorias=datos_eliminatorias, equipos=equipos)
# Actualizar clasificación de los grupos
def actualizar_clasificacion(local, resultado_local, resultado_visitante, visitante):
    # Convertir los resultados a enteros
    resultado_local = int(resultado_local) if resultado_local.isdigit() else None
    resultado_visitante = int(resultado_visitante) if resultado_visitante.isdigit() else None
    # Consultar si los equipos ya están en la clasificación
    clasificacion_local = JornadaEurocup.query.filter_by(equipo=local).first()
    clasificacion_visitante = JornadaEurocup.query.filter_by( equipo=visitante).first()
    # Si el local no existe, lo creamos
    if not clasificacion_local:
        clasificacion_local = JornadaEurocup( equipo=local, jugados=0, ganados=0, perdidos=0, puntos=0, pf=0, pc=0)
        db.session.add(clasificacion_local)  
    # Si el visitante no existe, lo creamos
    if not clasificacion_visitante:
        clasificacion_visitante = JornadaEurocup( equipo=visitante, jugados=0, ganados=0, perdidos=0, puntos=0, pf=0, pc=0)
        db.session.add(clasificacion_visitante)   
    # Actualizar los partidos jugados
    if resultado_local is not None and resultado_visitante is not None:
        clasificacion_local.jugados += 1
        clasificacion_visitante.jugados += 1       
        # Determinar el resultado del partido y actualizar clasificaciones
        if resultado_local > resultado_visitante:
            clasificacion_local.ganados += 1
            clasificacion_local.puntos += 2
            clasificacion_visitante.perdidos += 1
            clasificacion_visitante.puntos += 1
        elif resultado_local < resultado_visitante:
            clasificacion_visitante.ganados += 1
            clasificacion_visitante.puntos += 2
            clasificacion_local.perdidos += 1
            clasificacion_local.puntos += 1
        else:
            clasificacion_local.puntos += 1
            clasificacion_visitante.puntos += 1  
    # Guardar los cambios en la base de datos
    db.session.commit()
    return clasificacion_local, clasificacion_visitante
def obtener_jornadas_liga():

    jornadas = {
        'dia_1': [],
        'dia_2': [],
        'dia_3': [],
        'dia_4': []
    }

    partidos = EurocupAliados.query.filter(
        EurocupAliados.encuentros.in_(['dia_1', 'dia_2', 'dia_3', 'dia_4'])
    ).order_by(
        EurocupAliados.orden,
        EurocupAliados.id
    ).all()

    for partido in partidos:

        if partido.encuentros not in jornadas:
            jornadas[partido.encuentros] = []

        jornadas[partido.encuentros].append(partido)

    return jornadas
def obtener_eliminatorias():
    fases = ['partido1', 'partido2', 'partido3', '7º-8º', '5º-6º', 'semifinales', '3º-4º', 'final']
    eliminatorias = {fase: [] for fase in fases}

    partidos = EurocupAliados.query.filter(EurocupAliados.encuentros.in_(fases)).order_by(EurocupAliados.orden).all()

    for partido in partidos:
        eliminatorias[partido.encuentros].append(partido)

    return eliminatorias
# Recalcular clasificación
# Recalcular clasificación incluyendo equipos sin partidos
def recalcular_clasificacion(jornadas):
    clasificacion = {}
    
    # 1. Traer todos los equipos oficiales registrados en la base de datos
    equipos_registrados = EurocupEquipo.query.order_by(EurocupEquipo.equipo.asc()).all()
    
    # 2. Inicializar cada equipo registrado en la clasificación con estadísticas en 0
    for eq in equipos_registrados:
        nombre_eq = eq.equipo.strip()
        clasificacion[nombre_eq] = {
            'equipo': nombre_eq,
            'jugados': 0,
            'ganados': 0,
            'perdidos': 0,
            'puntos': 0,
            'favor': 0,
            'contra': 0
        }

    # 3. Procesar los partidos para ir sumando las estadísticas reales
    for nombre_jornada, partidos in jornadas.items():
        for p in partidos:
            if not p.local or not p.visitante:
                continue
                
            local = p.local.strip()
            visitante = p.visitante.strip()
            
            # Salvaguarda por si hay algún equipo escrito en partidos que no se registró en EurocupEquipo
            if local not in clasificacion:
                clasificacion[local] = {'equipo': local, 'jugados': 0, 'ganados': 0, 'perdidos': 0, 'puntos': 0, 'favor': 0, 'contra': 0}
            if visitante not in clasificacion:
                clasificacion[visitante] = {'equipo': visitante, 'jugados': 0, 'ganados': 0, 'perdidos': 0, 'puntos': 0, 'favor': 0, 'contra': 0}
            
            # 👉 Si no hay resultado válido asignado, saltamos el cálculo de puntos pero el equipo ya existe en el diccionario
            if not p.resultadoA or not p.resultadoB:
                continue
            if not p.resultadoA.isdigit() or not p.resultadoB.isdigit():
                continue
                
            resA = int(p.resultadoA)
            resB = int(p.resultadoB)
            
            clasificacion[local]['jugados'] += 1
            clasificacion[visitante]['jugados'] += 1
            clasificacion[local]['favor'] += resA
            clasificacion[local]['contra'] += resB
            clasificacion[visitante]['favor'] += resB
            clasificacion[visitante]['contra'] += resA
            
            if resA > resB:
                clasificacion[local]['ganados'] += 1
                clasificacion[local]['puntos'] += 2
                clasificacion[visitante]['perdidos'] += 1
                clasificacion[visitante]['puntos'] += 1
            elif resA < resB:
                clasificacion[visitante]['ganados'] += 1
                clasificacion[visitante]['puntos'] += 2
                clasificacion[local]['perdidos'] += 1
                clasificacion[local]['puntos'] += 1
            else:
                clasificacion[local]['puntos'] += 1
                clasificacion[visitante]['puntos'] += 1
                
    # 4. Ordenar la clasificación final por los criterios establecidos
    clasificacion_ordenada = sorted(
        clasificacion.items(),
        key=lambda x: (
            -x[1]["puntos"],
            -(x[1]["favor"] - x[1]["contra"]),
            -x[1]["favor"]
        )
    )
    
    return clasificacion_ordenada, equipos_registrados

# Modificar los partidos de los playoff
@aliados_route_bp.route('/modificar_eurocup_aliados/<string:encuentros>', methods=['POST'])
def modificar_eurocup_aliados(encuentros):
    try:
        num_partidos = int(request.form.get('num_partidos', 0))
        for i in range(num_partidos):
            partido_id = request.form.get(f'partido_id{i}')
            partido = EurocupAliados.query.get(int(partido_id))
            if partido:
                partido.fecha = request.form.get(f'fecha{i}', partido.fecha)
                partido.hora = request.form.get(f'hora{i}', partido.hora)
                partido.local = request.form.get(f'local{i}', partido.local)
                partido.resultadoA = request.form.get(f'resultadoA{i}', partido.resultadoA)
                partido.resultadoB = request.form.get(f'resultadoB{i}', partido.resultadoB)
                partido.visitante = request.form.get(f'visitante{i}', partido.visitante)
                partido.encuentros = encuentros
            db.session.commit()
            flash('Partidos modificados correctamente', 'success')
    except Exception as e:
        db.session.rollback()
        print(f"Error al modificar partidos: {e}")
        flash('Hubo un error al modificar los partidos', 'error')
    return redirect(url_for('aliados_route_bp.ver_eurocup_aliados'))
# Eliminar partidos Copa UEMC
@aliados_route_bp.route('/eliminar_eurocup_aliados/<string:identificador>', methods=['POST'])
def eliminar_eurocup_aliados(identificador):
    partidos = EurocupAliados.query.filter_by(encuentros=identificador).all()
    for p in partidos:
        db.session.delete(p)

    db.session.commit()
    return redirect(url_for('aliados_route_bp.ver_eurocup_aliados'))
# Mostrar Eurocup Aliados
@aliados_route_bp.route('/aliados_eurocup/')
def aliados_eurocup():
    jornadas = obtener_jornadas_liga()
    clasificacion, _ = recalcular_clasificacion(jornadas)
    partidos_schema = obtener_partidos_schema(jornadas)
    return render_template(
        'europa/aliados_eurocup.html',
        jornadas=jornadas,
        clasificacion=clasificacion,
        breadcrumb=jsonld(schema_breadcrumb_equipo("aliados")),
        schema_team=jsonld(
            schema_sports_team(
                "aliados",
                "https://deportesdelaciudad.es/aliados_eurocup/"
            )
        ),
        schema_competition=jsonld(
            schema_sports_competition(
                "aliados",
                "https://deportesdelaciudad.es/aliados_eurocup/"
            )
        ),
        schema_eventos=jsonld(
            schema_partidos(
                partidos_schema,
                "aliados",
                "https://deportesdelaciudad.es/aliados_eurocup/"
            )
        )        
    )
@aliados_route_bp.route('/aliados_eurocup2')
def aliados_eurocup2():
    eliminatorias = obtener_eliminatorias()
    partidos_schema = obtener_partidos_schema(eliminatorias)
    return render_template(
        'europa/aliados_eurocup2.html',
        eliminatorias=eliminatorias,
        breadcrumb=jsonld(schema_breadcrumb_equipo("aliados")),
        schema_team=jsonld(
            schema_sports_team(
                "aliados",
                "https://deportesdelaciudad.es/aliados_eurocup2"
            )
        ),
        schema_competition=jsonld(
            schema_sports_competition(
                "aliados",
                "https://deportesdelaciudad.es/aliados_eurocup2"
            ) 
        ),
        schema_eventos=jsonld(
            schema_partidos(
                partidos_schema,
                "aliados",
                "https://deportesdelaciudad.es/aliados_eurocup2"
            )
        )
    )    