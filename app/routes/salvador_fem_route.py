from flask import Blueprint, render_template, request, redirect, url_for, jsonify, flash
from sqlalchemy.orm import selectinload
from datetime import datetime
from collections import defaultdict
from collections import OrderedDict
from itertools import groupby
from sqlalchemy.orm import sessionmaker
from app.extensions import db
from app.routes.main import NOMBRES_EQUIPOS
from app.seo.schema import jsonld, obtener_partidos_schema, schema_breadcrumb_equipo, schema_partidos, schema_sports_competition, schema_sports_team
from ..models.historial import obtener_evolucion_puntos_rugby
from ..models.historial import Historial, Palmaress
from ..models.salvador_fem import JornadaSalvadorFem, SalvadorFemPartido, SalvadorFemClub, PlayoffSalvadorFem, CopaSalvadorFem, SupercopaIbericaSalvadorFem, EuropaSalvadorFem, Clasificacion, TemporadaSalvadorFem, SupercopaSalvadorFem

salvador_fem_route_bp = Blueprint('salvador_fem_route_bp', __name__)

# LIGA salvador fem
# Crear el calendario salvador_fem Fem.
@salvador_fem_route_bp.route('/admin/crear_calendario_salvador_fem', methods=['GET', 'POST'])
def ingresar_resultado_salvador_fem():
    if request.method == 'POST':
        temporada_nombre = request.form['temporada']
        nombre_jornada = request.form['nombre']
        num_partidos = int(request.form['num_partidos'])       
        # Crear la jornada y añadirla a la sesión
        temporada = TemporadaSalvadorFem.query.filter_by(nombre=temporada_nombre).first()
        if not temporada:
            temporada = TemporadaSalvadorFem(nombre=temporada_nombre, activa=False)
            db.session.add(temporada)
            db.session.flush()
        # 2. crear jornada correcta
        jornada = JornadaSalvadorFem(
            nombre=nombre_jornada,
            temporada_id=temporada.id
        )
        db.session.add(jornada)
        db.session.flush()  # Esto nos da el ID antes del commit        
        # Recorrer los partidos y añadirlos a la base de datos
        for i in range(num_partidos):

            local = request.form.get(f'local{i}')
            visitante = request.form.get(f'visitante{i}')

            resultadoA = request.form.get(f'resultadoA{i}')
            resultadoB = request.form.get(f'resultadoB{i}')
            # 🔥 CLAVE: ignorar partidos vacíos
            if not local or not visitante:
                continue

            partido = SalvadorFemPartido(
                jornada_id=jornada.id,
                fecha=request.form.get(f'fecha{i}'),
                hora=request.form.get(f'hora{i}'),
                local=local,
                visitante=visitante,
                resultadoA=resultadoA or "",
                resultadoB=resultadoB or "",
                bonusA=request.form.get(f'bonusA{i}') or 0,
                bonusB=request.form.get(f'bonusB{i}') or 0,
                orden=i
            )

            db.session.add(partido)
            # Confirmar todos los cambios en la base de datos
        db.session.commit()
        print("JORNADA:", jornada.nombre)
        print("PARTIDOS GUARDADOS:", len(jornada.partidos))
        # Redirigir al calendario después de crear la jornada
        return redirect(url_for('salvador_fem_route_bp.calendarios_salvador_fem'))
    # Si es un GET, renderizamos el formulario de creación
    return render_template('admin/calendarios/calend_salvador_fem.html')
# Ver calendario salvador_fem en Admin
@salvador_fem_route_bp.route('/admin/calendario_salvador_fem')
def calendarios_salvador_fem():
    temporada = TemporadaSalvadorFem.query.filter_by(activa=True).first()
    if temporada:
        jornadas = JornadaSalvadorFem.query.filter_by(
        temporada_id=temporada.id
        ).order_by(JornadaSalvadorFem.id.asc()).all()
    else:
        jornadas = []
    # Ordenar los partidos por el campo `orden` en cada jornada
    for jornada in jornadas:
        jornada.partidos = db.session.query(SalvadorFemPartido)\
            .filter_by(jornada_id=jornada.id)\
            .order_by(SalvadorFemPartido.orden.asc())\
            .all()
    return render_template('admin/calendarios/calend_salvador_fem.html', jornadas=jornadas)
# Modificar jornada
@salvador_fem_route_bp.route('/modificar_jornada_salvador_fem/<int:id>', methods=['GET', 'POST'])
def modificar_jornada_salvador_fem(id):
    jornada = db.session.query(JornadaSalvadorFem).filter(JornadaSalvadorFem.id == id).first()
    if jornada:
        if request.method == 'POST':
            nombre_jornada = request.form['nombre']
            num_partidos = int(request.form['num_partidos'])
            jornada.nombre = nombre_jornada  # Actualizar el nombre de la jornada          
            # Actualizar los partidos
            for i in range(num_partidos):
                partido_id = request.form[f'partido_id{i}']
                fecha = request.form[f'fecha{i}']
                hora = request.form[f'hora{i}']
                local = request.form[f'local{i}']
                bonusA = request.form[f'bonusA{i}']
                resultadoA = request.form[f'resultadoA{i}']
                resultadoB = request.form[f'resultadoB{i}']
                bonusB = request.form[f'bonusB{i}']
                visitante = request.form[f'visitante{i}']                
                # Obtener el partido correspondiente por ID
                partido = db.session.query(SalvadorFemPartido).filter(SalvadorFemPartido.id == partido_id).first()
                if partido:
                    partido.fecha = fecha
                    partido.hora = hora
                    partido.local = local
                    partido.bonusA = bonusA
                    partido.resultadoA = resultadoA
                    partido.resultadoB = resultadoB
                    partido.bonusB = bonusB
                    partido.visitante = visitante                 
                    orden = int(request.form.get(f'orden{i}', i))  # Usa 'i' como fallback
                    partido.orden = orden
            # Guardar cambios en la base de datos
            db.session.commit()
            return redirect(url_for('salvador_fem_route_bp.calendarios_salvador_fem'))
    return render_template('admin/calendarios/calend_salvador_fem.html', jornada=jornada)
# Eliminar jornada
@salvador_fem_route_bp.route('/eliminar_jornada_salvador_fem/<int:id>', methods=['GET','POST'])
def eliminar_jornada_salvador_fem(id):
    # Obtener la jornada
    jornada = db.session.query(JornadaSalvadorFem).filter(JornadaSalvadorFem.id == id).first()   
    if jornada:
        # Eliminar los partidos asociados a la jornada
        db.session.query(SalvadorFemPartido).filter(SalvadorFemPartido.jornada_id == id).delete()
        # Eliminar la jornada
        db.session.delete(jornada)       
        # Confirmar los cambios en la base de datos
        db.session.commit()
    # Redirigir al calendario después de eliminar la jornada
    return redirect(url_for('salvador_fem_route_bp.calendarios_salvador_fem'))
# Obtener datos salvador_fem
def obtener_datos_salvador_fem(nombre_temporada=None):
    if nombre_temporada is None:
        temporada = TemporadaSalvadorFem.query.filter_by(activa=True).first()
    else:
        temporada = TemporadaSalvadorFem.query.filter_by(
            nombre=nombre_temporada
        ).first()
    
    if not temporada:
        return []
    
    jornadas = sorted(temporada.jornadas, key=lambda j: j.id)
    
    if not jornadas:
        return []
    
    ids_jornadas = [jornada.id for jornada in jornadas]
    
    partidos = (
        SalvadorFemPartido.query
        .filter(SalvadorFemPartido.jornada_id.in_(ids_jornadas))
        .order_by(
            SalvadorFemPartido.jornada_id.asc(),
            SalvadorFemPartido.orden.asc()
        ).all())
    
    partidos_por_jornada = {
        jornada.id: [] for jornada in jornadas
    }
    
    for partido in partidos:
        partidos_por_jornada[partido.jornada_id].append(partido)
    
    return [
        {
            "nombre": jornada.nombre,
            "partidos": partidos_por_jornada[jornada.id]
        }
        for jornada in jornadas
    ]
total_partidos_temporada_salvador_fem = 18
total_partidos_temporada_grupos_salvador_fem = 5
# Función para separar fases de la temporada
def separar_fases(data):
    fase_regular = []
    fase_liguilla = []

    for jornada in data:
        nombre = jornada['nombre'].lower()

        if "grupo a" in nombre or "grupo b" in nombre or "liguilla" in nombre:
            fase_liguilla.append(jornada)
        else:
            fase_regular.append(jornada)

    return fase_regular, fase_liguilla
# Calendario salvador_fem Fem
@salvador_fem_route_bp.route('/equipos_rugby/calendario_salvador_fem')
def calendario_salvador_fem():
    datos = obtener_datos_salvador_fem()
    equipo_salvador_fem = NOMBRES_EQUIPOS["salvador_fem"]
    tabla_partidos_salvador_fem = {}
    # Iteramos sobre cada jornada y partido
    for jornada in datos:
        for partido in jornada['partidos']:
            equipo_local = partido.local
            equipo_visitante = partido.visitante
            resultado_local = partido.resultadoA
            resultado_visitante = partido.resultadoB                 
            # Verificamos si el Caja está jugando
            if equipo_local in equipo_salvador_fem or equipo_visitante in equipo_salvador_fem:
                # Determinamos el equipo contrario y los resultados
                if equipo_local in equipo_salvador_fem:
                    equipo_contrario = equipo_visitante
                    resultado_a = resultado_local
                    resultado_b = resultado_visitante
                    rol_salvador_fem = 'C'
                else:
                    equipo_contrario = equipo_local
                    resultado_a = resultado_local
                    resultado_b = resultado_visitante
                    rol_salvador_fem = 'F'                
                # Verificamos si el equipo contrario no está en la tabla
                if equipo_contrario not in tabla_partidos_salvador_fem:
                    tabla_partidos_salvador_fem[equipo_contrario] = {'jornadas': {}}                                       
                # Verificamos si es el primer o segundo enfrentamiento
                if 'primer_enfrentamiento' not in tabla_partidos_salvador_fem[equipo_contrario]:
                    tabla_partidos_salvador_fem[equipo_contrario]['primer_enfrentamiento'] = jornada['nombre']
                    tabla_partidos_salvador_fem[equipo_contrario]['resultadoA'] = resultado_a
                    tabla_partidos_salvador_fem[equipo_contrario]['resultadoB'] = resultado_b
                elif 'segundo_enfrentamiento' not in tabla_partidos_salvador_fem[equipo_contrario]:
                    tabla_partidos_salvador_fem[equipo_contrario]['segundo_enfrentamiento'] = jornada['nombre']
                    tabla_partidos_salvador_fem[equipo_contrario]['resultadoAA'] = resultado_a
                    tabla_partidos_salvador_fem[equipo_contrario]['resultadoBB'] = resultado_b                 
                # Agregamos la jornada y resultados
                if jornada['nombre'] not in tabla_partidos_salvador_fem[equipo_contrario]['jornadas']:
                    tabla_partidos_salvador_fem[equipo_contrario]['jornadas'][jornada['nombre']] = {
                        'resultadoA': resultado_a,
                        'resultadoB': resultado_b,
                        'rol_salvador_fem': rol_salvador_fem
                    }               
                # Asignamos los resultados según el rol del Vrac
                if equipo_local == equipo_contrario or equipo_visitante == equipo_contrario:
                    if not tabla_partidos_salvador_fem[equipo_contrario]['jornadas'][jornada['nombre']]['resultadoA']:
                        tabla_partidos_salvador_fem[equipo_contrario]['jornadas'][jornada['nombre']]['resultadoA'] = resultado_a
                        tabla_partidos_salvador_fem[equipo_contrario]['jornadas'][jornada['nombre']]['resultadoB'] = resultado_b
                        tabla_partidos_salvador_fem[equipo_contrario]['jornadas'][jornada['nombre']]['rol_salvador_fem'] = rol_salvador_fem
                    else:
                        tabla_partidos_salvador_fem[equipo_contrario]['jornadas'][jornada['nombre']]['resultadoAA'] = resultado_a
                        tabla_partidos_salvador_fem[equipo_contrario]['jornadas'][jornada['nombre']]['resultadoBB'] = resultado_b
                        tabla_partidos_salvador_fem[equipo_contrario]['jornadas'][jornada['nombre']]['rol_salvador_fem'] = rol_salvador_fem
                else:
                    if not tabla_partidos_salvador_fem[equipo_contrario]['jornadas'][jornada['nombre']]['resultadoAA']:
                        tabla_partidos_salvador_fem[equipo_contrario]['jornadas'][jornada['nombre']]['resultadoAA'] = resultado_a
                        tabla_partidos_salvador_fem[equipo_contrario]['jornadas'][jornada['nombre']]['resultadoBB'] = resultado_b
                        tabla_partidos_salvador_fem[equipo_contrario]['jornadas'][jornada['nombre']]['rol_salvador_fem'] = rol_salvador_fem
                    else:
                        tabla_partidos_salvador_fem[equipo_contrario]['jornadas'][jornada['nombre']]['resultadoAA'] = resultado_a
                        tabla_partidos_salvador_fem[equipo_contrario]['jornadas'][jornada['nombre']]['resultadoBB'] = resultado_b
                        tabla_partidos_salvador_fem[equipo_contrario]['jornadas'][jornada['nombre']]['rol_salvador_fem'] = rol_salvador_fem
    partidos_schema = obtener_partidos_schema(datos)                    
    return render_template(
        'equipos_vall/calendario_salvador_fem.html', 
        tabla_partidos_salvador_fem=tabla_partidos_salvador_fem,
        breadcrumb=jsonld(schema_breadcrumb_equipo("salvador_fem")),
        schema_team=jsonld(
            schema_sports_team(
                "salvador_fem",
                "https://deportesdelaciudad.es/equipos_rugby/calendario_salvador_fem"
            )
        ),
        schema_competition=jsonld(
            schema_sports_competition(
                "salvador_fem",
                "https://deportesdelaciudad.es/equipos_rugby/calendario_salvador_fem"
            )
        ),
        schema_eventos=jsonld(
            schema_partidos(
                partidos_schema,
                "salvador_fem",
                "https://deportesdelaciudad.es/equipos_rugby/calendario_salvador_fem"
            )
        )
    )
# Jornadas El salvador_fem
@salvador_fem_route_bp.route('/equipos_rugby/resultados_salvador_fem')
def resultados_salvador_fem():
    datos = obtener_datos_salvador_fem()
    nuevos_datos_salvador_fem = [dato for dato in datos if dato]
    jornada_activa = None
    # Buscar primera jornada sin completar
    for i, jornada in enumerate(nuevos_datos_salvador_fem):
        jornada_completa = all(
            p.resultadoA not in (None, "") and
            p.resultadoB not in (None, "")
            for p in jornada['partidos']
        )
        if not jornada_completa:
            jornada_activa = jornada['nombre']
            break
    # Si todas están completas mostrar la última
    if jornada_activa is None and nuevos_datos_salvador_fem:
        jornada_activa = nuevos_datos_salvador_fem[-1]['nombre']
    partidos_schema = obtener_partidos_schema(nuevos_datos_salvador_fem)    
    return render_template(
        'equipos_vall/jornadas_salvador_fem.html',
        nuevos_datos_salvador_fem=nuevos_datos_salvador_fem,
        jornada_activa=jornada_activa,
        breadcrumb=jsonld(schema_breadcrumb_equipo("salvador_fem")),
        schema_team=jsonld(
            schema_sports_team(
                "salvador_fem",
                "https://deportesdelaciudad.es/equipos_rugby/resultados_salvador_fem"
            )
        ),
        schema_competition=jsonld(
            schema_sports_competition(
                "salvador_fem",
                "https://deportesdelaciudad.es/equipos_rugby/resultados_salvador_fem"
            )
        ),
        schema_eventos=jsonld(
            schema_partidos(
                partidos_schema,
                "salvador_fem",
                "https://deportesdelaciudad.es/equipos_rugby/resultados_salvador_fem"
            )
        )
    )
# Jornada 0 El salvador_fem
@salvador_fem_route_bp.route('/admin/jornada0_salvador_fem', methods=['GET', 'POST'])
def jornada0_salvador_fem():
    if request.method == 'POST':
        if 'equipo' in request.form:
            club = request.form['equipo']
            if club:
                nuevo_club = SalvadorFemClub(nombre=club)
                db.session.add(nuevo_club)
                db.session.commit()
            return redirect(url_for('salvador_fem_route_bp.jornada0_salvador_fem'))
    clubs = SalvadorFemClub.query.all()  # Obtener todos los clubes de PostgreSQL
    return render_template('admin/clubs/clubs_salvador_fem.html', clubs=clubs) 
# Eliminar clubs jornada 0
@salvador_fem_route_bp.route('/eliminar_club_salvador_fem/<int:club_id>', methods=['POST'])
def eliminar_club_salvador_fem(club_id):
    club = SalvadorFemClub.query.get(club_id)
    if club:
        db.session.delete(club)
        db.session.commit()
    return redirect(url_for('salvador_fem_route_bp.jornada0_salvador_fem'))
# Crear la clasificación CPLV Caja
def generar_clasificacion_analisis_rugby_salvador_fem(data):
    clasificacion = defaultdict(lambda: {
        'puntos': 0,
        'jugados': 0,
        'ganados': 0,
        'empatados': 0,
        'perdidos': 0,
        'favor': 0,
        'contra': 0,
        'diferencia_goles': 0,
        'bonus': 0
    })
    for jornada in data:
        if hasattr(jornada, "partidos"):
            partidos = jornada.partidos
        else:
            partidos = jornada["partidos"]
        for partido in partidos:
            if (
                partido.resultadoA in (None, '')
                or partido.resultadoB in (None, '')
            ):
                continue
            try:
                a = int(partido.resultadoA)
                b = int(partido.resultadoB)
                ba = int(partido.bonusA or 0)
                bb = int(partido.bonusB or 0)
            except:
                continue

            local = partido.local
            visitante = partido.visitante

            # RESULTADO BASE
            if a > b:
                clasificacion[local]['puntos'] += 4
                clasificacion[local]['ganados'] += 1
                clasificacion[visitante]['perdidos'] += 1

            elif a < b:
                clasificacion[visitante]['puntos'] += 4
                clasificacion[visitante]['ganados'] += 1
                clasificacion[local]['perdidos'] += 1

            else:
                clasificacion[local]['puntos'] += 2
                clasificacion[visitante]['puntos'] += 2
                clasificacion[local]['empatados'] += 1
                clasificacion[visitante]['empatados'] += 1

            # 🔥 BONUS SOLO SI ES 1
            if ba == 1:
                clasificacion[local]['bonus'] += 1
                clasificacion[local]['puntos'] += 1   # si bonus suma a puntos

            if bb == 1:
                clasificacion[visitante]['bonus'] += 1
                clasificacion[visitante]['puntos'] += 1

            # stats
            clasificacion[local]['jugados'] += 1
            clasificacion[visitante]['jugados'] += 1

            clasificacion[local]['favor'] += a
            clasificacion[local]['contra'] += b
            clasificacion[visitante]['favor'] += b
            clasificacion[visitante]['contra'] += a

            clasificacion[local]['diferencia_goles'] += (a - b)
            clasificacion[visitante]['diferencia_goles'] += (b - a)

    return [
        {'equipo': k, 'datos': v}
        for k, v in clasificacion.items()
    ]  
# Deshacer desempates
def aplicar_h2h_en_empates(clasificacion, data):

    for i in range(len(clasificacion)-1):

        equipo1 = clasificacion[i]
        equipo2 = clasificacion[i+1]

        if equipo1['datos']['puntos'] == equipo2['datos']['puntos']:

            ganador = None

            for jornada in data:
                for partido in jornada.partidos:

                    local = partido.local
                    visitante = partido.visitante

                    if (
                        (local == equipo1['equipo'] and visitante == equipo2['equipo']) or
                        (local == equipo2['equipo'] and visitante == equipo1['equipo'])
                    ):

                        try:
                            a = int(partido.resultadoA)
                            b = int(partido.resultadoB)
                        except:
                            continue

                        if local == equipo1['equipo']:
                            if a > b:
                                ganador = equipo1['equipo']
                            elif b > a:
                                ganador = equipo2['equipo']
                        else:
                            if a > b:
                                ganador = equipo2['equipo']
                            elif b > a:
                                ganador = equipo1['equipo']

            if ganador == equipo2['equipo']:
                clasificacion[i], clasificacion[i+1] = clasificacion[i+1], clasificacion[i]

    return clasificacion
# Ruta para mostrar la clasificación y análisis del Vrac
@salvador_fem_route_bp.route('/equipos_rugby/clasif_salvador_fem')
def clasif_analisis_salvador_fem():
    data = obtener_datos_salvador_fem()
    fase_regular, fase_liguilla = separar_fases(data)

    # 🔥 1. CLASIFICACIÓN BASE (GENERAL)
    base = generar_clasificacion_analisis_rugby_salvador_fem(fase_regular)
    clubs = SalvadorFemClub.query.all()

    for club in clubs:
        if not any(e['equipo'] == club.nombre for e in base):
            base.append({
                'equipo': club.nombre,
                'datos': {
                    'puntos': 0,
                    'jugados': 0,
                    'ganados': 0,
                    'empatados': 0,
                    'perdidos': 0,
                    'favor': 0,
                    'contra': 0,
                    'diferencia_goles': 0,
                    'bonus': 0
                }
            })
    base_dict = {e['equipo']: e['datos'] for e in base}

    # 🔥 2. FUNCIÓN ARRASTRE LIGUILLA
    def sumar_liguilla(grupo_data):
        liga = generar_clasificacion_analisis_rugby_salvador_fem(grupo_data)

        resultado = {}

        for e in liga:
            equipo = e['equipo']

            datos_base = base_dict.get(equipo, {
                'puntos': 0,
                'jugados': 0,
                'ganados': 0,
                'empatados': 0,
                'perdidos': 0,
                'favor': 0,
                'contra': 0,
                'diferencia_goles': 0,
                'bonus': 0
            })

            d = e['datos']

            resultado[equipo] = {
                'puntos': datos_base['puntos'] + d['puntos'],
                'jugados': datos_base['jugados'] + d['jugados'],
                'ganados': datos_base['ganados'] + d['ganados'],
                'empatados': datos_base['empatados'] + d['empatados'],
                'perdidos': datos_base['perdidos'] + d['perdidos'],
                'favor': datos_base['favor'] + d['favor'],
                'contra': datos_base['contra'] + d['contra'],
                'diferencia_goles': datos_base['diferencia_goles'] + d['diferencia_goles'],
                'bonus': datos_base['bonus'] + d['bonus']
            }

        return [{'equipo': k, 'datos': v} for k, v in resultado.items()]

    # 🔥 3. GRUPOS
    grupoA_data = [j for j in fase_liguilla if "grupo a" in j['nombre'].lower()]
    grupoB_data = [j for j in fase_liguilla if "grupo b" in j['nombre'].lower()]

    grupoA = sumar_liguilla(grupoA_data)
    grupoB = sumar_liguilla(grupoB_data)

    # 🔥 4. ORDEN GENERAL
    clasificacion_general = sorted(
        base,
        key=lambda x: (
            x['datos']['puntos'],
            x['datos']['diferencia_goles'],
            x['datos']['favor']
        ),
        reverse=True
    )

    # 🔥 5. ORDEN GRUPOS
    grupoA = sorted(grupoA, key=lambda x: (
        x['datos']['puntos'],
        x['datos']['diferencia_goles'],
        x['datos']['favor']
    ), reverse=True)

    grupoB = sorted(grupoB, key=lambda x: (
        x['datos']['puntos'],
        x['datos']['diferencia_goles'],
        x['datos']['favor']
    ), reverse=True)

    # 🔥 6. INDEXADO
    clasificacion_general_indexed = [
        {'index': i + 1, **e}
        for i, e in enumerate(clasificacion_general)
    ]

    grupoA_indexed = [
        {'index': i + 1, **e}
        for i, e in enumerate(grupoA)
    ]

    grupoB_indexed = [
        {'index': i + 5, **e}
        for i, e in enumerate(grupoB)
    ]

    return render_template(
        'equipos_vall/clasif_salvador_fem.html',
        clasificacion_general_indexed=clasificacion_general_indexed,
        grupoA2=grupoA_indexed,
        grupoB2=grupoB_indexed,
        breadcrumb=jsonld(schema_breadcrumb_equipo("salvador_fem")),
        schema_team=jsonld(
            schema_sports_team(
                "salvador_fem",
                "https://deportesdelaciudad.es/equipos_rugby/clasif_salvador_fem"
            )
        ),
        schema_competition=jsonld(
            schema_sports_competition(
                "salvador_fem",
                "https://deportesdelaciudad.es/equipos_rugby/clasif_salvador_fem"
            )
        )
    )
# TEMPORADAS Panteras
@salvador_fem_route_bp.route('/admin/temporadas_salvador_fem')
def temporadas_salvador_fem():
    temporadas = TemporadaSalvadorFem.query.order_by(
        TemporadaSalvadorFem.id.desc()
    ).all()
    return render_template(
        'admin/temporadas/temporada_salvador_fem.html',
        temporadas=temporadas
    )
# ACTIVAR Y DESACTIVAR TEMPORADAS
@salvador_fem_route_bp.route('/activar_temporada_salvador_fem/<int:id>')
def activar_temporada_salvador_fem(id):
    TemporadaSalvadorFem.query.update({"activa": False})
    temporada = TemporadaSalvadorFem.query.get_or_404(id)
    temporada.activa = True
    db.session.commit()
    return redirect(url_for('salvador_fem_route_bp.temporadas_salvador_fem')) 

# HISTORIAL EL salvador_fem FEM.
# Creación del historial de temporadas de El salvador_fem Fem.
@salvador_fem_route_bp.route("/admin/crear_historial_salvador_fem", methods=["GET", "POST"])
def crear_historial_salvador_fem():
    if request.method == "POST":
        historial = Historial(
            deporte="rugby",
            equipo="El Salvador Fem.",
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
        return redirect(url_for("salvador_fem_route_bp.crear_historial_salvador_fem"))
    historial = (Historial.query.filter_by(
        deporte="rugby",
        equipo="El Salvador Fem."
    ).order_by(Historial.temporada.desc()).all()
                 )
    temporadas = TemporadaSalvadorFem.query.order_by(
        TemporadaSalvadorFem.nombre.desc()
    ).all()
    return render_template(
        "admin/historial/historial.html",
        historial=historial,
        temporadas=temporadas,
        deporte="rugby",
        equipo="El Salvador Fem.",
        crear_url="salvador_fem_route_bp.crear_historial_salvador_fem",
        modificar_url="salvador_fem_route_bp.modificar_historial_salvador_fem",
        eliminar_url="salvador_fem_route_bp.eliminar_historial_salvador_fem"
    )
# Eliminar historial de temporadas de El salvador_fem Fem
@salvador_fem_route_bp.route("/admin/eliminar_historial_salvador_fem/<int:id>", methods=["POST"])
def eliminar_historial_salvador_fem(id):
    historial = Historial.query.get_or_404(id)
    db.session.delete(historial)
    db.session.commit()
    return redirect(url_for("salvador_fem_route_bp.crear_historial_salvador_fem"))
# Modificar historial de temporadas de El salvador_fem Fem
@salvador_fem_route_bp.route("/admin/modificar_historial_salvador_fem/<int:id>", methods=["POST"])
def modificar_historial_salvador_fem(id):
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
    return redirect(url_for("salvador_fem_route_bp.crear_historial_salvador_fem"))
# Ver Historial de temporadas de El Salvador Fem en la página principal
@salvador_fem_route_bp.route("/salvador_fem/historial")
def historial_salvador_fem():
    historial = (Historial.query.filter_by(
        deporte="rugby",
        equipo="El Salvador Fem."
    ).order_by(Historial.temporada.desc()).all())
    # GRÁFICO TEMPORADAS
    labels_temporadas = [h.temporada for h in historial]
    puntos_temporadas = [h.puntos for h in historial]
    # GRÁFICO JORNADAS
    temporadas = TemporadaSalvadorFem.query.order_by(TemporadaSalvadorFem.id).all()
    todas_jornadas = (
    JornadaSalvadorFem.query
    .options(selectinload(JornadaSalvadorFem.partidos))
    .order_by(
        JornadaSalvadorFem.temporada_id.asc(),
        JornadaSalvadorFem.id.asc()
    ).all())
    
    jornadas_por_temporada = {}
    
    for jornada in todas_jornadas:
        jornadas_por_temporada.setdefault(
            jornada.temporada_id, []
        ).append(jornada)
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
            deporte="rugby",
            equipo="El Salvador Fem."
        ).order_by(Palmaress.orden.asc(),Palmaress.temporada.desc()).all())
    palmares = OrderedDict()
    for titulo in titulos:
        if titulo.competicion not in palmares:
            palmares[titulo.competicion] = []
        palmares[titulo.competicion].append(titulo)
    labels_jornadas = []
    for i, temporada in enumerate(temporadas):
        jornadas = (
            JornadaSalvadorFem.query.filter_by(temporada_id=temporada.id)
            .order_by(JornadaSalvadorFem.id)
            .all()
        )
        if not jornadas:
            continue
        labels, puntos = obtener_evolucion_puntos_rugby(
            jornadas, "salvador_fem")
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
        "historia/historia_salvador_fem.html",
        historial=historial,
        labels_temporadas=labels_temporadas,
        puntos_temporadas=puntos_temporadas,
        labels_jornadas=labels_jornadas,
        datasets_jornadas=datasets_jornadas,
        palmares=palmares,
        deporte="Rugby",
        equipo="El Salvador Fem.",
        breadcrumb=jsonld(schema_breadcrumb_equipo("salvador_fem")),
        schema_team=jsonld(
            schema_sports_team(
                "salvador_fem",
                "https://deportesdelaciudad.es/salvador_fem/historial"
            )
        ),
        schema_competition=jsonld(
            schema_sports_competition(
                "salvador_fem",
                "https://deportesdelaciudad.es/salvador_fem/historial"
            )
        )
  )
    
# PALMARES EL salvador_fem FEM.
# Crear Palmares de El salvador_fem Fem
@salvador_fem_route_bp.route("/admin/crear_palmares_salvador_fem", methods=["GET", "POST"])
def crear_palmares_salvador_fem():
    if request.method == "POST":
        titulo = Palmaress(
            deporte="rugby",
            equipo="El Salvador Fem.",
            temporada=request.form.get("temporada"),
            competicion=request.form.get("competicion"),
            imagen=request.form.get("imagen"),
            orden=int(request.form.get("orden", 0))
        )
        db.session.add(titulo)
        db.session.commit()
        return redirect(url_for("salvador_fem_route_bp.crear_palmares_salvador_fem"))
    palmares = (
        Palmaress.query.filter_by(
            deporte="rugby",
            equipo="El Salvador Fem."
        )
        .order_by(
            Palmaress.orden.asc(),
            Palmaress.temporada.desc()
        )
        .all()
    )
    return render_template(
        "admin/historial/palmares.html",
        palmares=palmares,
        deporte="Rugby",
        equipo="El Salvador Fem.",
        crear_url="salvador_fem_route_bp.crear_palmares_salvador_fem",
        modificar_url="salvador_fem_route_bp.modificar_palmares_salvador_fem",
        eliminar_url="salvador_fem_route_bp.eliminar_palmares_salvador_fem",
    )
# Modificar Palmares de El salvador_fem Fem.
@salvador_fem_route_bp.route("/admin/modificar_palmares_salvador_fem/<int:id>", methods=["POST"])
def modificar_palmares_salvador_fem(id):
    titulo = Palmaress.query.get_or_404(id)
    titulo.temporada = request.form.get("temporada")
    titulo.competicion = request.form.get("competicion")
    titulo.imagen = request.form.get("imagen")
    titulo.orden = request.form.get("orden")
    db.session.commit()
    return redirect(url_for("salvador_fem_route_bp.crear_palmares_salvador_fem"))
# Eliminar Palmares de El salvador_fem Fem
@salvador_fem_route_bp.route("/admin/eliminar_palmares_salvador_fem/<int:id>", methods=["POST"])
def eliminar_palmares_salvador_fem(id):
    titulo = Palmaress.query.get_or_404(id)
    db.session.delete(titulo)
    db.session.commit()
    return redirect(url_for("salvador_fem_route_bp.crear_palmares_salvador_fem"))

# PLAYOFF salvador_fem
# Crear formulario para los playoff
@salvador_fem_route_bp.route('/admin/crear_playoff_salvador_fem', methods=['GET', 'POST'])
def crear_playoff_salvador_fem():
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
            partido = PlayoffSalvadorFem(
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
        return redirect(url_for('salvador_fem_route_bp.ver_playoff_salvador_fem'))
    return render_template('admin/playoffs/playoff_salvador_fem.html')
# Ver encuentros playoff en Admin
@salvador_fem_route_bp.route('/admin/playoff_salvador_fem/')
def ver_playoff_salvador_fem():
    eliminatorias = ['cuartos' ,'semifinales', 'final']
    datos_eliminatorias = {}
    for eliminatoria in eliminatorias:
        partidos = PlayoffSalvadorFem.query.filter_by(eliminatoria=eliminatoria).order_by(PlayoffSalvadorFem.orden).all()
        datos_eliminatorias[eliminatoria] = partidos
    return render_template('admin/playoffs/playoff_salvador_fem.html', datos_eliminatorias=datos_eliminatorias)
# Modificar los partidos de los playoff
@salvador_fem_route_bp.route('/modificar_playoff_salvador_fem/<string:eliminatoria>', methods=['GET', 'POST'])
def modificar_playoff_salvador_fem(eliminatoria):
    if request.method == 'POST':
        num_partidos = int(request.form.get('num_partidos', 0))
        for i in range(num_partidos):
            partido_id = request.form.get(f'partido_id{i}')
            if not partido_id:
                continue
            partido_obj = PlayoffSalvadorFem.query.get(int(partido_id))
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
        return redirect(url_for('salvador_fem_route_bp.ver_playoff_salvador_fem'))
    # Si el método es GET, retorna el flujo habitual (en este caso no es necesario cambiarlo)
    return redirect(url_for('salvador_fem_route_bp.ver_playoff_salvador_fem'))
# Eliminar los partidos de los playoff
@salvador_fem_route_bp.route('/eliminar_playoff_salvador_fem/<string:eliminatoria>', methods=['POST'])
def eliminar_playoff_salvador_fem(eliminatoria):
    partidos = PlayoffSalvadorFem.query.filter_by(eliminatoria=eliminatoria).all()
    for partido in partidos:
        db.session.delete(partido)
    db.session.commit()
    flash(f'Eliminatoria {eliminatoria} eliminada correctamente', 'success')
    return redirect(url_for('salvador_fem_route_bp.ver_playoff_salvador_fem'))
# Mostrar los playoffs del CPLV Caja Rural
@salvador_fem_route_bp.route('/playoffs_salvador_fem/')
def playoffs_salvador_fem():
    eliminatorias = ['cuartos', 'semifinales', 'final']
    datos_playoff = {}
    for eliminatoria in eliminatorias:
        partidos = PlayoffSalvadorFem.query.filter_by(eliminatoria=eliminatoria).all()
        datos_playoff[eliminatoria] = partidos   
    partidos_schema = obtener_partidos_schema(eliminatorias)     
    return render_template(
        'playoff/salvador_fem_playoff.html', 
        datos_playoff=datos_playoff,
        breadcrumb=jsonld(schema_breadcrumb_equipo("salvador_fem")),
        schema_team=jsonld(
            schema_sports_team(
                "salvador_fem",
                "https://deportesdelaciudad.es/playoffs_salvador_fem"
            )
        ),
        schema_competition=jsonld(
            schema_sports_competition(
                "salvador_fem",
                "https://deportesdelaciudad.es/playoffs_salvador_fem"
            )
        ),
        schema_eventos=jsonld(
            schema_partidos(
                partidos_schema,
                "salvador_fem",
                "https://deportesdelaciudad.es/playoffs_salvador_fem"
            )
        )
    )

# COPA EL salvador_fem
# Crear formulario de la Copa salvador_fem Fem.
@salvador_fem_route_bp.route('/admin/crear_copa_salvador_fem', methods=['GET', 'POST'])
def crear_copa_salvador_fem():
    if request.method == 'POST':
        eliminatoria = request.form.get('eliminatoria')       
        max_partidos = {
            'octavos': 8,
            'cuartos_oro': 4,
            'semifinales_oro': 2,
            'final_oro': 1,
            'cuartos_plata': 4,
            'semifinales_plata': 2,
            'final_plata': 1
        }.get(eliminatoria, 0)
        num_partidos_str = request.form.get('num_partidos', '0').strip()
        num_partidos = int(num_partidos_str) if num_partidos_str else 0
        if num_partidos < 0 or num_partidos > max_partidos:
            return "Número de partidos no válido"
        for i in range(num_partidos):
            partido = CopaSalvadorFem(
                encuentros = eliminatoria,
                fecha = request.form.get(f'fecha{i}', ''),
                hora = request.form.get(f'hora{i}', ''),
                local = request.form.get(f'local{i}', ''),
                resultadoA = request.form.get(f'resultadoA{i}', ''),
                resultadoB = request.form.get(f'resultadoB{i}', ''),
                visitante = request.form.get(f'visitante{i}', '')
            )
            db.session.add(partido)
        db.session.commit()
        return redirect(url_for('salvador_fem_route_bp.ver_copa_salvador_fem'))
    return render_template('admin/copa/copa_salvador_fem.html')
# Ver encuentros copa en Admin
@salvador_fem_route_bp.route('/admin/copa_salvador_fem/')
def ver_copa_salvador_fem():
    eliminatorias = ['octavos', 'cuartos_oro' ,'semifinales_oro', 'final_oro', 'cuartos_plata', 'semifinales_plata', 'final_plata']
    datos_eliminatorias = {}
    for eliminatoria in eliminatorias:
        partidos = CopaSalvadorFem.query.filter_by(encuentros=eliminatoria).order_by(CopaSalvadorFem.orden).all()
        datos_eliminatorias[eliminatoria] = partidos
    return render_template('admin/copa/copa_salvador_fem.html', datos_eliminatorias=datos_eliminatorias)
# Modificar los partidos de la Copa
@salvador_fem_route_bp.route('/modificar_copa_salvador_fem/<string:eliminatoria>', methods=['GET', 'POST'])
def modificar_copa_salvador_fem(eliminatoria):
    if request.method == 'POST':
        num_partidos = int(request.form.get('num_partidos', 0))
        for i in range(num_partidos):
            partido_id = request.form.get(f'partido_id{i}')
            if not partido_id:
                continue
            partido_obj = CopaSalvadorFem.query.get(int(partido_id))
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
        return redirect(url_for('salvador_fem_route_bp.ver_copa_salvador_fem'))
    # Si el método es GET, retorna el flujo habitual (en este caso no es necesario cambiarlo)
    return redirect(url_for('salvador_fem_route_bp.ver_copa_salvador_fem'))
# Eliminar los partidos de la copa
@salvador_fem_route_bp.route('/eliminar_copa_salvador_fem/<string:eliminatoria>', methods=['POST'])
def eliminar_copa_salvador_fem(eliminatoria):
    partidos = CopaSalvadorFem.query.filter_by(encuentros=eliminatoria).all()
    for partido in partidos:
        db.session.delete(partido)
    db.session.commit()
    flash(f'Eliminatoria {eliminatoria} eliminada correctamente', 'success')
    return redirect(url_for('salvador_fem_route_bp.ver_copa_salvador_fem'))
# Mostrar los playoffs del CPLV Caja Rural
@salvador_fem_route_bp.route('/copas_salvador_fem/')
def copas_salvador_fem():
    eliminatorias = ['octavos', 'cuartos_oro', 'semifinales_oro', 'final_oro', 'cuartos_plata', 'semifinales_plata', 'final_plata']
    datos_copa = {}
    for eliminatoria in eliminatorias:
        partidos = CopaSalvadorFem.query.filter_by(encuentros=eliminatoria).all()
        datos_copa[eliminatoria] = partidos 
    partidos_schema = obtener_partidos_schema(eliminatorias)      
    return render_template(
        'copas/salvador_fem_copa.html', 
        datos_copa=datos_copa,
        breadcrumb=jsonld(schema_breadcrumb_equipo("salvador_fem")),
        schema_team=jsonld(
            schema_sports_team(
                "salvador_fem",
                "https://deportesdelaciudad.es/copa_salvador_fem"
            )
        ),
        schema_competition=jsonld(
            schema_sports_competition(
                "salvador_fem",
                "https://deportesdelaciudad.es/copa_salvador_fem"
            )
        ),
        schema_eventos=jsonld(
            schema_partidos(
                partidos_schema,
                "salvador_fem",
                "https://deportesdelaciudad.es/copa_salvador_fem"
            )     
        )
    )

# SUPERCOPA salvador_fem
# Crear formulario para la supercopa
@salvador_fem_route_bp.route('/admin/crear_supercopa_salvador_fem', methods=['GET', 'POST'])
def crear_supercopa_aliados():
    if request.method == 'POST':
        eliminatoria = request.form.get('eliminatoria')       
        max_partidos = {
            'final': 1
        }.get(eliminatoria, 0)
        num_partidos_str = request.form.get('num_partidos', '0').strip()
        num_partidos = int(num_partidos_str) if num_partidos_str else 0
        if num_partidos < 0 or num_partidos > max_partidos:
            return "Número de partidos no válido"
        for i in range(num_partidos):
            partido = SupercopaSalvadorFem(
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
        return redirect(url_for('salvador_fem_route_bp.ver_supercopa_salvador_fem'))
    return render_template('admin/supercopa/supercopa_salvador_fem.html')
# Ver encuentros supercopa en Admin
@salvador_fem_route_bp.route('/admin/supercopa_salvador_fem/')
def ver_supercopa_salvador_fem():
    eliminatorias = ['final']
    datos_eliminatorias = {}
    for eliminatoria in eliminatorias:
        partidos = SupercopaSalvadorFem.query.filter_by(eliminatoria=eliminatoria).order_by(SupercopaSalvadorFem.orden).all()
        datos_eliminatorias[eliminatoria] = partidos
    return render_template('admin/supercopa/supercopa_salvador_fem.html', datos_eliminatorias=datos_eliminatorias)
# Modificar los partidos de la supercopa
@salvador_fem_route_bp.route('/modificar_supercopa_salvador_fem/<string:eliminatoria>', methods=['GET', 'POST'])
def modificar_supercopa_salvador_fem(eliminatoria):
    if request.method == 'POST':
        num_partidos = int(request.form.get('num_partidos', 0))
        for i in range(num_partidos):
            partido_id = request.form.get(f'partido_id{i}')
            if not partido_id:
                continue
            partido_obj = SupercopaSalvadorFem.query.get(int(partido_id))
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
        return redirect(url_for('salvador_fem_route_bp.ver_supercopa_salvador_fem'))
    # Si el método es GET, retorna el flujo habitual (en este caso no es necesario cambiarlo)
    return redirect(url_for('salvador_fem_route_bp.ver_supercopa_salvador_fem'))
# Eliminar los partidos de la copa
@salvador_fem_route_bp.route('/eliminar_supercopa_salvador_fem/<string:eliminatoria>', methods=['POST'])
def eliminar_supercopa_salvador_fem(eliminatoria):
    partidos = SupercopaSalvadorFem.query.filter_by(eliminatoria=eliminatoria).all()
    for partido in partidos:
        db.session.delete(partido)
    db.session.commit()
    return redirect(url_for('salvador_fem_route_bp.ver_supercopa_salvador_fem'))
# Mostrar la supercopa del salvador_fem
@salvador_fem_route_bp.route('/supercopas_salvador_fem/')
def supercopas_salvador_fem():
    eliminatorias = ['final']
    datos_supercopa = {}
    for eliminatoria in eliminatorias:
        partidos = SupercopaSalvadorFem.query.filter_by(eliminatoria=eliminatoria).all()
        datos_supercopa[eliminatoria] = partidos   
    partidos_schema = obtener_partidos_schema(datos_supercopa)    
    return render_template('supercopas/salvador_fem_supercopa.html', 
                        datos_supercopa=datos_supercopa,
                        breadcrumb=jsonld(schema_breadcrumb_equipo("salvador_fem")),
                        schema_team=jsonld(
                            schema_sports_team(
                                "salvador_fem",
                                "https://deportesdelaciudad.es/supercopas_salvador_fem/"
                            )
                        ),
                        schema_competition=jsonld(
                            schema_sports_competition(
                                "salvador_fem",
                                "https://deportesdelaciudad.es/supercopas_salvador_fem/"
                            )
                        ),
                        schema_eventos=jsonld(
                            schema_partidos(
                                partidos_schema,
                                "salvador_fem",
                                "https://deportesdelaciudad.es/supercopas_salvador_fem/"
                            )
                        )
    )

# SUPERCOPA IBERICA Salvador fem
# Crear formulario para la supercopa
@salvador_fem_route_bp.route('/admin/crear_supercopa_iberica_salvador_fem', methods=['GET', 'POST'])
def crear_supercopa_iberica_salvador_fem():
    if request.method == 'POST':
        eliminatoria = request.form.get('eliminatoria')       
        max_partidos = {
            'final': 1
        }.get(eliminatoria, 0)
        num_partidos_str = request.form.get('num_partidos', '0').strip()
        num_partidos = int(num_partidos_str) if num_partidos_str else 0
        if num_partidos < 0 or num_partidos > max_partidos:
            return "Número de partidos no válido"
        for i in range(num_partidos):
            partido = SupercopaIbericaSalvadorFem(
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
        return redirect(url_for('salvador_fem_route_bp.ver_supercopa_iberica_salvador_fem'))
    return render_template('admin/supercopaIberica/supercopa_iberica_salvador_fem.html')
# Ver encuentros supercopa en Admin
@salvador_fem_route_bp.route('/admin/supercopa_iberica_salvador_fem/')
def ver_supercopa_iberica_salvador_fem():
    eliminatorias = ['final']
    datos_eliminatorias = {}
    for eliminatoria in eliminatorias:
        partidos = SupercopaIbericaSalvadorFem.query.filter_by(eliminatoria=eliminatoria).order_by(SupercopaIbericaSalvadorFem.orden).all()
        datos_eliminatorias[eliminatoria] = partidos
    return render_template('admin/supercopaIberica/supercopa_iberica_salvador_fem.html', datos_eliminatorias=datos_eliminatorias)
# Modificar los partidos de la supercopa
@salvador_fem_route_bp.route('/modificar_supercopa_iberica_salvador_fem/<string:eliminatoria>', methods=['GET', 'POST'])
def modificar_supercopa_iberica_salvador_fem(eliminatoria):
    if request.method == 'POST':
        num_partidos = int(request.form.get('num_partidos', 0))
        for i in range(num_partidos):
            partido_id = request.form.get(f'partido_id{i}')
            if not partido_id:
                continue
            partido_obj = SupercopaIbericaSalvadorFem.query.get(int(partido_id))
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
        return redirect(url_for('salvador_fem_route_bp.ver_supercopa_iberica_salvador_fem'))
    # Si el método es GET, retorna el flujo habitual (en este caso no es necesario cambiarlo)
    return redirect(url_for('salvador_fem_route_bp.ver_supercopa_iberica_salvador_fem'))
# Eliminar los partidos de la copa
@salvador_fem_route_bp.route('/eliminar_supercopa_iberica_salvador_fem/<string:eliminatoria>', methods=['POST'])
def eliminar_supercopa_iberica_salvador_fem(eliminatoria):
    partidos = SupercopaIbericaSalvadorFem.query.filter_by(eliminatoria=eliminatoria).all()
    for partido in partidos:
        db.session.delete(partido)
    db.session.commit()
    return redirect(url_for('salvador_fem_route_bp.ver_supercopa_iberica_salvador_fem'))
# Mostrar la supercopa del salvador
@salvador_fem_route_bp.route('/copa_iberica_salvador_fem/')
def copa_iberica_salvador_fem():
    eliminatorias = ['final']
    datos_supercopa = {}
    for eliminatoria in eliminatorias:
        partidos = SupercopaIbericaSalvadorFem.query.filter_by(eliminatoria=eliminatoria).all()
        datos_supercopa[eliminatoria] = partidos   
    partidos_schema = obtener_partidos_schema(datos_supercopa)    
    return render_template('supercopasIberica/salvador_fem_supercopa_iberica.html', 
                        datos_supercopa=datos_supercopa,
                        breadcrumb=jsonld(schema_breadcrumb_equipo("salvador_fem")),
                        schema_team=jsonld(
                            schema_sports_team(
                                "salvador_fem",
                                "https://deportesdelaciudad.es/copa_iberica_salvador_fem/"
                            )
                        ),
                        schema_competition=jsonld(
                            schema_sports_competition(
                                "salvador_fem",
                                "https://deportesdelaciudad.es/copa_iberica_salvador_fem/"
                            )
                        ),
                        schema_eventos=jsonld(
                            schema_partidos(
                                partidos_schema,
                                "salvador_fem",
                                "https://deportesdelaciudad.es/copa_iberica_salvador_fem/"
                            )
                        )
    )    