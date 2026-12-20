"""Genera la Sesión 2 de la Práctica 6 (Realidad Mixta con Meta XR + MRUK) en Content/Fotogrametria.

Piezas: entrada (IA_ReiniciarObjeto / IMC_MR), SM_Relieve (provisional si aún no hay FBX),
M_Relieve, BP_Relieve (agarrable, ColocarEn), BP_XRPawnMR + BP_GameModeMR (passthrough persistente),
BP_GestorMR (MRUK: carga escena, oculta geometría, coloca en la mesa, reinicio), BP_FichaInfo (mejora),
BP_Habitacion (habitación virtual: suelo, 4 paredes y mesa; se usa cuando no hay habitación de Meta XR)
y el nivel L_MR.

Ejecutar:  powershell -File run.ps1 build_p6
"""
import os
import sys
import traceback

import unreal

TOOLS = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, TOOLS)
import p6dsl  # noqa: E402
from p6dsl import BT  # noqa: E402

LOG = []


def log(*a):
    s = ' '.join(str(x) for x in a)
    LOG.append(s)
    unreal.log(s)


ROOT = '/Game/Fotogrametria'
INDIR = ROOT + '/Input'
MAP = ROOT + '/L_MR'                       # principal: habitación virtual siempre visible
MAP_SIM = ROOT + '/L_MR_Simulador'         # secundario: el peluche sobre la mesa de la habitación del simulador (MRUK)
EAL = unreal.EditorAssetLibrary
AT = unreal.AssetToolsHelpers.get_asset_tools()
SUB = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
MEL = unreal.MaterialEditingLibrary
EAS = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
LES = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)

GRAB = '/Game/XRFramework/Blueprints/BP_GrabComponent.BP_GrabComponent_C'
p6dsl.CLASSES['BP_GrabComponent'] = GRAB
W = p6dsl.write


def cls_path(name):
    return f'{ROOT}/{name}.{name}_C'


def fresh(path):
    if EAL.does_asset_exist(path):
        EAL.delete_asset(path)


def comp_objs(bp):
    out = {}
    for h in SUB.k2_gather_subobject_data_for_blueprint(bp):
        d = SUB.k2_find_subobject_data_from_handle(h)
        o = unreal.SubobjectDataBlueprintFunctionLibrary.get_object(d)
        if o:
            out[o.get_name().replace('_GEN_VARIABLE', '')] = (h, o)
    return out


def add_comp(bp, name, cls, parent=None, props=None):
    parent = parent or SUB.k2_gather_subobject_data_for_blueprint(bp)[0]
    h, fail = SUB.add_new_subobject(unreal.AddNewSubobjectParams(parent_handle=parent, new_class=cls, blueprint_context=bp))
    if str(fail):
        log('ADD COMP FAIL', bp.get_name(), name, fail)
    SUB.rename_subobject(h, name)
    o = unreal.SubobjectDataBlueprintFunctionLibrary.get_object(SUB.k2_find_subobject_data_from_handle(h))
    for k, v in (props or {}).items():
        o.set_editor_property(k, v)
    return h, o


def var(bp, name, typ, editable=False):
    BT.add_variable(bp, name, typ)
    if editable:
        unreal.BlueprintEditorLibrary.set_blueprint_variable_instance_editable(bp, name, True)


def ovar(bp, name, cls, editable=False):
    c = cls if isinstance(cls, unreal.Class) else (unreal.load_class(None, cls) if isinstance(cls, str) else cls.static_class())
    BT.add_object_variable(bp, name, c)
    if editable:
        unreal.BlueprintEditorLibrary.set_blueprint_variable_instance_editable(bp, name, True)


def fn(bp, name, inputs=(), outputs=()):
    g = BT.add_function_graph(bp, name)
    for pname, ptype in inputs:
        BT.add_function_param(g, pname, ptype, True)
    for pname, ptype in outputs:
        BT.add_function_param(g, pname, ptype, False)
    return g


def custom_event(bp, name):
    g = BT.get_graph(bp, 'EventGraph')
    unreal.BlueprintGraphEditor.get_graph_editor(g).add_custom_event_node(name)


def compile_bp(bp):
    try:
        BT.compile_blueprint(bp)
    except Exception as e:  # noqa
        log('COMPILE EXC', bp.get_name(), e)


def finish(bp):
    p6dsl.compile_and_report(bp)
    EAL.save_loaded_asset(bp)
    log('OK', bp.get_name())


def vec(x, y, z):
    f = lambda v: v if isinstance(v, str) else float(v)  # noqa: E731
    return f'(Math|Vector|MakeVector :X {f(x)} :Y {f(y)} :Z {f(z)})'


ISVALID = '(Fn|/Script/Engine.KismetSystemLibrary:IsValid :Object {})'
CAM = '(Camera|GetCameraLocation :self (Game|GetPlayerCameraManager :PlayerIndex 0))'


# ---------------------------------------------------------------- limpieza (orden de dependencias)

def limpiar():
    # L_MR es el mapa de arranque: se abre uno vacío para poder borrar sus Blueprints
    unreal.EditorLoadingAndSavingUtils.new_blank_map(False)
    for n in ['L_MR', 'L_MR_Simulador', 'BP_GestorMR', 'BP_Habitacion', 'BP_FichaInfo', 'BP_GameModeMR', 'BP_XRPawnMR', 'BP_Relieve']:
        fresh(f'{ROOT}/{n}')
        if EAL.does_asset_exist(f'{ROOT}/{n}'):
            log('NO SE PUDO BORRAR', n)
    fresh('/Game/P6Tmp')


# ---------------------------------------------------------------- entrada

def build_input():
    if EAL.does_asset_exist(INDIR + '/IMC_MR'):
        imc = unreal.load_asset(INDIR + '/IMC_MR')
        log('input ya existe', [(m.get_editor_property('action').get_name(), str(m.get_editor_property('key').get_editor_property('key_name'))) for m in imc.get_editor_property('default_key_mappings').get_editor_property('mappings')])
        return
    ia = AT.create_asset('IA_ReiniciarObjeto', INDIR, unreal.InputAction, unreal.InputAction_Factory())
    ia.set_editor_property('value_type', unreal.InputActionValueType.BOOLEAN)
    EAL.save_loaded_asset(ia)
    imc = AT.create_asset('IMC_MR', INDIR, unreal.InputMappingContext, unreal.InputMappingContext_Factory())
    for k in ['OculusTouch_Right_A_Click', 'OculusTouch_Left_X_Click', 'R']:
        key = unreal.Key()
        key.set_editor_property('key_name', k)
        imc.map_key(ia, key)
    EAL.save_loaded_asset(imc)
    log('input OK')


# ---------------------------------------------------------------- malla y material provisionales

def build_placeholder_mesh():
    """Si aún no se ha importado el escaneo, SM_Relieve es una caja de 30x30x10 cm con la base en Z=0.
    importar_relieve.py la sustituye por el FBX de RealityScan conservando las referencias."""
    path = ROOT + '/SM_Relieve'
    if EAL.does_asset_exist(path):
        sm = unreal.load_asset(path)
        if EAL.get_metadata_tag(sm, 'P6Provisional') != '1':
            log('SM_Relieve ya importado (no se toca)')
            return
        EAL.delete_asset(path)
    EAL.duplicate_asset('/Engine/BasicShapes/Cube', path)
    sm = unreal.load_asset(path)
    ns = sm.get_editor_property('nanite_settings')
    ns.set_editor_property('enabled', False)
    sm.set_editor_property('nanite_settings', ns)
    smes = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
    if smes:
        bs = smes.get_lod_build_settings(sm, 0)
        bs.set_editor_property('build_scale3d', unreal.Vector(0.3, 0.3, 0.1))
        smes.set_lod_build_settings(sm, 0, bs)
    else:
        bs = unreal.EditorStaticMeshLibrary.get_lod_build_settings(sm, 0)
        bs.set_editor_property('build_scale3d', unreal.Vector(0.3, 0.3, 0.1))
        unreal.EditorStaticMeshLibrary.set_lod_build_settings(sm, 0, bs)
    EAL.set_metadata_tag(sm, 'P6Provisional', '1')
    EAL.save_loaded_asset(sm)
    log('SM_Relieve bounds', sm.get_bounds().box_extent)
    log('SM_Relieve provisional OK')


def build_material():
    path = ROOT + '/M_Relieve'
    if EAL.does_asset_exist(path):
        log('M_Relieve ya existe (no se toca)')
        return
    m = AT.create_asset('M_Relieve', ROOT, unreal.Material, unreal.MaterialFactoryNew())
    c = MEL.create_material_expression(m, unreal.MaterialExpressionVectorParameter, -400, 0)
    c.set_editor_property('parameter_name', 'Color')
    c.set_editor_property('default_value', unreal.LinearColor(0.55, 0.42, 0.25, 1))
    MEL.connect_material_property(c, '', unreal.MaterialProperty.MP_BASE_COLOR)
    r = MEL.create_material_expression(m, unreal.MaterialExpressionConstant, -400, 200)
    r.set_editor_property('r', 0.7)
    MEL.connect_material_property(r, '', unreal.MaterialProperty.MP_ROUGHNESS)
    MEL.recompile_material(m)
    EAL.save_loaded_asset(m)
    sm = unreal.load_asset(ROOT + '/SM_Relieve')
    sm.set_material(0, m)
    EAL.save_loaded_asset(sm)
    log('M_Relieve provisional OK')


# ---------------------------------------------------------------- BP_Relieve

def build_relieve():
    path = ROOT + '/BP_Relieve'
    EAL.duplicate_asset('/Game/XRFramework/Blueprints/BP_Grabbable_SmallCube', path)
    bp = unreal.load_asset(path)
    p6dsl.CLASSES['BP_Relieve'] = cls_path('BP_Relieve')
    comps = comp_objs(bp)
    log('BP_Relieve comps', list(comps))
    hm, mesh = comps['StaticMesh']
    SUB.rename_subobject(hm, 'Malla')
    mesh.set_editor_property('static_mesh', unreal.load_asset(ROOT + '/SM_Relieve'))
    mesh.set_editor_property('relative_scale3d', unreal.Vector(1, 1, 1))
    mesh.set_editor_property('override_materials', [])
    bi = mesh.get_editor_property('body_instance')
    bi.set_editor_property('simulate_physics', True)
    bi.set_editor_property('override_mass', True)
    bi.set_editor_property('mass_in_kg_override', 4.0)
    mesh.set_editor_property('body_instance', bi)
    _, grab = comps['GrabComponent']
    sm = unreal.load_asset(ROOT + '/SM_Relieve')
    centro = sm.get_bounds().origin
    grab.set_editor_property('relative_location', centro)
    compile_bp(bp)
    fn(bp, 'ColocarEn', [('Destino', 'Transform')])
    compile_bp(bp)
    W(BT.get_graph(bp, 'ColocarEn'), f'''
(fn ColocarEn (Destino)
  (if (GetOf|BP_GrabComponent|bIsHeld :self (Get|GrabComponent))
    (CallOf|BP_GrabComponent|TryRelease :self (Get|GrabComponent)))
  (Physics|SetSimulatePhysics :self (Get|Malla) :bSimulate false)
  (Transformation|SetActorTransform :NewTransform Destino :bSweep false :bTeleport true)
  (Physics|SetSimulatePhysics :self (Get|Malla) :bSimulate true)
  (Physics|SetPhysicsLinearVelocity :self (Get|Malla) :NewVel {vec(0, 0, 0)})
  (Physics|SetPhysicsAngularVelocityinDegrees :self (Get|Malla) :NewAngVel {vec(0, 0, 0)}))''', 'Relieve.ColocarEn')
    finish(bp)


# ---------------------------------------------------------------- pawn y game mode

def build_pawn_gamemode():
    parent = unreal.load_asset('/Game/XRFramework/Blueprints/BP_XRPawn').generated_class()
    bp = BT.create(ROOT, 'BP_XRPawnMR', parent)
    compile_bp(bp)
    # EventPossessed no pisa el BeginPlay del padre (tracking origin, contextos de entrada).
    W(BT.get_graph(bp, 'EventGraph'), '''
(event EventPossessed (NewController)
  (Passthrough|Persistent|InitializePersistentPassthrough :self (GameInstanceSubsystems|GetOculusXRPassthroughSubsystem)))''', 'Pawn.Passthrough')
    finish(bp)

    gparent = unreal.load_asset('/Game/XRFramework/Blueprints/BP_XRGameMode').generated_class()
    gm = BT.create(ROOT, 'BP_GameModeMR', gparent)
    compile_bp(gm)
    cdo = unreal.get_default_object(unreal.load_class(None, cls_path('BP_GameModeMR')))
    cdo.set_editor_property('default_pawn_class', unreal.load_class(None, cls_path('BP_XRPawnMR')))
    finish(gm)


# ---------------------------------------------------------------- ficha informativa (mejora)

def build_ficha():
    bp = BT.create(ROOT, 'BP_FichaInfo', unreal.Actor.static_class())
    p6dsl.CLASSES['BP_FichaInfo'] = cls_path('BP_FichaInfo')
    h, t = add_comp(bp, 'Texto', unreal.TextRenderComponent, None, {
        'text': 'Objeto escaneado\nFotogrametria - Practica 6',
        'world_size': 3.0,
        'horizontal_alignment': unreal.HorizTextAligment.EHTA_CENTER,
        'vertical_alignment': unreal.VerticalTextAligment.EVRTA_TEXT_CENTER,
        'text_render_color': unreal.Color(255, 245, 220, 255)})
    t.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
    ovar(bp, 'Objetivo', unreal.Actor, editable=True)
    var(bp, 'Altura', 'float', editable=True)
    compile_bp(bp)
    W(BT.get_graph(bp, 'EventGraph'), f'''
(event EventTick (DeltaSeconds)
  (if {ISVALID.format('(Get|Objetivo)')}
    (bind pos (+ (Transformation|GetActorLocation :self (Get|Objetivo)) {vec(0, 0, '(Get|Altura)')}))
    (Transformation|SetActorLocation :NewLocation pos :bSweep false :bTeleport true)
    (bind dir (- {CAM} pos))
    (Transformation|SetActorRotation :NewRotation (Math|Rotator|MakeRotator :Roll 0.0 :Pitch 0.0 :Yaw (Math|Trig|Atan2(Degrees) :Y (.y dir) :X (.x dir))) :bTeleportPhysics true)))''', 'Ficha.Tick')
    compile_bp(bp)
    cdo = unreal.get_default_object(unreal.load_class(None, cls_path('BP_FichaInfo')))
    cdo.set_editor_property('Altura', 42.0)
    finish(bp)


# ---------------------------------------------------------------- habitación virtual

# Medidas en cm. La habitación está centrada en el origen (donde aparece el jugador, mirando a +X).
HAB = dict(lado=500.0, alto=260.0, grosor=10.0,
           mesa_x=120.0, mesa_largo=70.0, mesa_ancho=120.0, mesa_alto=75.0, tablero=4.0, pata=5.0)


def build_habitacion():
    """BP_Habitacion: suelo, cuatro paredes y una mesa hechos con el cubo de 1 m del motor.
    PuntoMesa marca el centro del tablero: ahí se coloca el objeto escaneado."""
    bp = BT.create(ROOT, 'BP_Habitacion', unreal.Actor.static_class())
    p6dsl.CLASSES['BP_Habitacion'] = cls_path('BP_Habitacion')
    cubo = unreal.load_asset('/Engine/BasicShapes/Cube')
    m_suelo = unreal.load_asset('/Game/LevelPrototyping/Materials/MI_PrototypeGrid_TopDark')
    m_pared = unreal.load_asset('/Game/LevelPrototyping/Materials/MI_PrototypeGrid_Gray')
    m_mesa = unreal.load_asset('/Game/LevelPrototyping/Materials/MI_PrototypeGrid_Gray_02')
    L, A, G = HAB['lado'], HAB['alto'], HAB['grosor']

    def caja(nombre, centro, tam, mat):
        _, o = add_comp(bp, nombre, unreal.StaticMeshComponent)
        o.set_editor_property('static_mesh', cubo)
        o.set_editor_property('relative_location', unreal.Vector(*centro))
        o.set_editor_property('relative_scale3d', unreal.Vector(tam[0] / 100, tam[1] / 100, tam[2] / 100))
        o.set_editor_property('override_materials', [mat])
        o.set_editor_property('mobility', unreal.ComponentMobility.STATIC)

    caja('Suelo', (0, 0, -G / 2), (L + 2 * G, L + 2 * G, G), m_suelo)
    caja('Pared_Frente', (L / 2 + G / 2, 0, A / 2), (G, L + 2 * G, A), m_pared)
    caja('Pared_Atras', (-L / 2 - G / 2, 0, A / 2), (G, L + 2 * G, A), m_pared)
    caja('Pared_Izquierda', (0, -L / 2 - G / 2, A / 2), (L, G, A), m_pared)
    caja('Pared_Derecha', (0, L / 2 + G / 2, A / 2), (L, G, A), m_pared)

    mx, ml, ma, mh, t, p = HAB['mesa_x'], HAB['mesa_largo'], HAB['mesa_ancho'], HAB['mesa_alto'], HAB['tablero'], HAB['pata']
    caja('Mesa_Tablero', (mx, 0, mh - t / 2), (ml, ma, t), m_mesa)
    hp = mh - t
    for i, (sx, sy) in enumerate([(1, 1), (1, -1), (-1, 1), (-1, -1)], 1):
        caja(f'Mesa_Pata{i}', (mx + sx * (ml / 2 - p), sy * (ma / 2 - p), hp / 2), (p, p, hp), m_mesa)

    _, punto = add_comp(bp, 'PuntoMesa', unreal.SceneComponent)
    punto.set_editor_property('relative_location', unreal.Vector(mx, 0, mh))
    finish(bp)


# ---------------------------------------------------------------- gestor MR

def build_gestor():
    bp = BT.create(ROOT, 'BP_GestorMR', unreal.Actor.static_class())
    p6dsl.CLASSES['BP_GestorMR'] = cls_path('BP_GestorMR')
    ovar(bp, 'Relieve', cls_path('BP_Relieve'), editable=True)
    ovar(bp, 'Spawner', '/Script/MRUtilityKit.MRUKAnchorActorSpawner', editable=True)
    var(bp, 'MostrarHabitacion', 'bool', editable=True)
    ovar(bp, 'Habitacion', cls_path('BP_Habitacion'), editable=True)
    var(bp, 'ForzarHabitacionVirtual', 'bool', editable=True)
    var(bp, 'TransformMesa', 'Transform')
    var(bp, 'AlturaSuelo', 'float')
    var(bp, 'EscenaCargada', 'bool')
    fn(bp, 'ConfigurarHabitacion')
    fn(bp, 'ColocarSobreMesa')
    fn(bp, 'MirarAlJugador', [('Posicion', 'Vector')], [('Resultado', 'Transform')])
    fn(bp, 'PuntoDelanteDelJugador', [], [('Punto', 'Vector')])
    fn(bp, 'ReiniciarObjeto')
    fn(bp, 'TrasCargar')
    fn(bp, 'AlternarHabitacion')
    fn(bp, 'UsarHabitacionVirtual')
    fn(bp, 'VerHabitacionVirtual', [('Visible', 'bool')])
    custom_event(bp, 'CargarEscena')
    compile_bp(bp)
    G = lambda n: BT.get_graph(bp, n)  # noqa: E731

    W(G('ConfigurarHabitacion'), '''
(fn ConfigurarHabitacion ()
  (bind actores (MRUtilityKit|GetSpawnedActors :self (Get|Spawner)))
  (for a actores
    (Rendering|SetActorHiddenInGame :self a :bNewHidden (not (Get|MostrarHabitacion)))))''', 'Gestor.Configurar')

    W(G('MirarAlJugador'), f'''
(fn MirarAlJugador (Posicion)
  (bind dir (- {CAM} Posicion))
  (bind rot (Math|Rotator|MakeRotator :Roll 0.0 :Pitch 0.0 :Yaw (Math|Trig|Atan2(Degrees) :Y (.y dir) :X (.x dir))))
  (return (Math|Transform|MakeTransform :Location Posicion :Rotation rot :Scale {vec(1, 1, 1)})))''', 'Gestor.Mirar')

    W(G('PuntoDelanteDelJugador'), f'''
(fn PuntoDelanteDelJugador ()
  (bind cm (Game|GetPlayerCameraManager :PlayerIndex 0))
  (bind fw (Transformation|GetActorForwardVector :self cm))
  (bind cam (Camera|GetCameraLocation :self cm))
  (bind plano (Math|Vector|Normalize :A {vec('(.x fw)', '(.y fw)', 0)}))
  (bind p (+ cam (* plano 80.0)))
  (return {vec('(.x p)', '(.y p)', '(+ (Get|AlturaSuelo) 1.0)')}))''', 'Gestor.Delante')

    W(G('ColocarSobreMesa'), f'''
(fn ColocarSobreMesa ()
  (bind room (MRUtilityKit|GetCurrentRoom :self (GameInstanceSubsystems|GetMRUKSubsystem)))
  (bind suelo (MRUtilityKit|GetFirstAnchorbyLabel :self room :Label "FLOOR"))
  (if {ISVALID.format('suelo')}
    (Set|AlturaSuelo (.z (Transformation|GetActorLocation :self suelo))))
  (Set|EscenaCargada true)
  (bind mesa (MRUtilityKit|GetFirstAnchorbyLabel :self room :Label "TABLE"))
  (if {ISVALID.format('mesa')}
    (bind (sup dist) (MRUtilityKit|GetClosestSurfacePosition :self mesa :TestPosition (+ (Transformation|GetActorLocation :self mesa) {vec(0, 0, 100)})))
    (Set|TransformMesa (Call|MirarAlJugador :Posicion (+ sup {vec(0, 0, 0.5)})))
    (CallOf|BP_Relieve|ColocarEn :self (Get|Relieve) :Destino (Get|TransformMesa))
    (else
      (Development|PrintString :InString "No hay mesa en la habitacion: el objeto se coloca delante del jugador")
      (Set|TransformMesa (Call|MirarAlJugador :Posicion (Call|PuntoDelanteDelJugador)))
      (CallOf|BP_Relieve|ColocarEn :self (Get|Relieve) :Destino (Get|TransformMesa)))))''', 'Gestor.Mesa')

    W(G('ReiniciarObjeto'), '''
(fn ReiniciarObjeto ()
  (CallOf|BP_Relieve|ColocarEn :self (Get|Relieve) :Destino (Get|TransformMesa)))''', 'Gestor.Reiniciar')

    W(G('UsarHabitacionVirtual'), f'''
(fn UsarHabitacionVirtual ()
  (if {ISVALID.format('(Get|Habitacion)')}
    (Call|VerHabitacionVirtual :Visible true)
    (Set|AlturaSuelo (.z (Transformation|GetActorLocation :self (Get|Habitacion))))
    (Set|EscenaCargada true)
    (Set|TransformMesa (Call|MirarAlJugador :Posicion (+ (Transformation|GetWorldLocation :self (GetOf|BP_Habitacion|PuntoMesa :self (Get|Habitacion))) {vec(0, 0, 0.5)})))
    (CallOf|BP_Relieve|ColocarEn :self (Get|Relieve) :Destino (Get|TransformMesa))))''', 'Gestor.Virtual')

    W(G('VerHabitacionVirtual'), f'''
(fn VerHabitacionVirtual (Visible)
  (if {ISVALID.format('(Get|Habitacion)')}
    (Rendering|SetActorHiddenInGame :self (Get|Habitacion) :bNewHidden (not Visible))
    (Collision|SetActorEnableCollision :self (Get|Habitacion) :bNewActorEnableCollision Visible)))''', 'Gestor.VerVirtual')

    # Con la habitación real de Meta XR (Quest o simulador) se oculta la virtual: el passthrough muestra la real.
    W(G('TrasCargar'), '''
(fn TrasCargar ()
  (Call|VerHabitacionVirtual :Visible false)
  (Call|ConfigurarHabitacion)
  (Call|ColocarSobreMesa))''', 'Gestor.TrasCargar')

    W(G('AlternarHabitacion'), '''
(fn AlternarHabitacion ()
  (Set|MostrarHabitacion (not (Get|MostrarHabitacion)))
  (Call|ConfigurarHabitacion))''', 'Gestor.Alternar')

    unreal.load_asset(INDIR + '/IA_ReiniciarObjeto')
    nia = BT.create_node(G('EventGraph'), 'Input|EnhancedActionEvents|IA_ReiniciarObjeto', unreal.IntPoint(0, 1600))
    # El DSL no reconoce los eventos de Enhanced Input como entrada: se cablea a mano Started -> ReiniciarObjeto
    ncall = BT.create_node(G('EventGraph'), 'Call|ReiniciarObjeto', unreal.IntPoint(400, 1600))
    ia_out = {p.name: p.pin_id for p in BT._get_node_info(nia).output_pins}
    call_in = {p.name: p.pin_id for p in BT._get_node_info(ncall).input_pins}
    log('IA pins', list(ia_out), list(call_in))
    BT.connect_pins(ia_out['Started'], call_in['execute'])
    W(G('EventGraph'), '''
(event EventBeginPlay
  (bind pc (Game|GetPlayerController :PlayerIndex 0))
  (Input|EnableInput :self self :PlayerController pc)
  (Input|AddMappingContext :self (PlayerController|LocalPlayerSubsystems|GetEnhancedInputLocalPlayerSubsystem pc) :MappingContext "/Game/Fotogrametria/Input/IMC_MR.IMC_MR" :Priority 1)
  (Call|UsarHabitacionVirtual)
  (if (not (Get|ForzarHabitacionVirtual))
    (Call|CargarEscena)))

(event Custom|CargarEscena
  (MRUtilityKit|LoadScenefromDeviceAsync
    (:Success
      (Utilities|Time|SetTimerbyFunctionName :Object self :FunctionName "TrasCargar" :Time 0.5 :bLooping false))
    (:Failure
      (Development|PrintString :InString "Sin habitacion de Meta XR (abre con LanzarConSimulador.bat): reintentando" :Duration 2.0)
      (Utilities|Time|SetTimerbyFunctionName :Object self :FunctionName "CargarEscena" :Time 3.0 :bLooping false))))

(event EventTick (DeltaSeconds)
  (if (Get|EscenaCargada)
    (if {valido}
      (if (< (.z (Transformation|GetActorLocation :self (Get|Relieve))) (- (Get|AlturaSuelo) 100.0))
        (Call|ReiniciarObjeto)))))'''.replace('{valido}', ISVALID.format('(Get|Relieve)')), 'Gestor.Events')
    finish(bp)


# ---------------------------------------------------------------- nivel

def build_level(mapa=MAP, virtual=True):
    """virtual=True: habitación virtual siempre visible (L_MR).
    virtual=False: sin habitación virtual; MRUK carga la del simulador/Quest y el gestor pone el objeto en su mesa."""
    LES.new_level(mapa)
    world = unreal.EditorLevelLibrary.get_editor_world()

    ps = EAS.spawn_actor_from_class(unreal.PlayerStart, unreal.Vector(0, 0, 0), unreal.Rotator(0, 0, 0))
    ps.set_actor_label('PlayerStart')

    dl = EAS.spawn_actor_from_class(unreal.DirectionalLight, unreal.Vector(0, 0, 300), unreal.Rotator(roll=0, pitch=-50, yaw=-30))
    dl.set_actor_label('DirectionalLight')
    dlc = dl.get_component_by_class(unreal.DirectionalLightComponent)
    dlc.set_mobility(unreal.ComponentMobility.MOVABLE)
    dlc.set_intensity(4.0)

    sl = EAS.spawn_actor_from_class(unreal.SkyLight, unreal.Vector(0, 0, 250), unreal.Rotator(0, 0, 0))
    sl.set_actor_label('SkyLight')
    slc = sl.get_component_by_class(unreal.SkyLightComponent)
    slc.set_mobility(unreal.ComponentMobility.MOVABLE)
    slc.set_editor_property('source_type', unreal.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
    slc.set_editor_property('cubemap', unreal.load_asset('/Engine/MapTemplates/Sky/DaylightAmbientCubemap'))

    spawner_cls = unreal.load_class(None, '/Script/MRUtilityKit.MRUKAnchorActorSpawner')
    sp = EAS.spawn_actor_from_class(spawner_cls, unreal.Vector(0, 0, 0), unreal.Rotator(0, 0, 0))
    sp.set_actor_label('MRUK_AnchorActorSpawner')
    for k, v in [('procedural_material', unreal.load_asset('/Game/XRFramework/Materials/MI_Grid_Default'))]:
        try:
            sp.set_editor_property(k, v)
        except Exception as e:  # noqa
            log('SPAWNER PROP FAIL', k, e)
    try:
        log('spawn_mode', sp.get_editor_property('spawn_mode'))
    except Exception as e:  # noqa
        log('spawn_mode ?', e)

    hab = None
    if virtual:
        hab = EAS.spawn_actor_from_class(unreal.load_class(None, cls_path('BP_Habitacion')), unreal.Vector(0, 0, 0), unreal.Rotator(0, 0, 0))
        hab.set_actor_label('Habitacion')
        nav = EAS.spawn_actor_from_class(unreal.NavMeshBoundsVolume, unreal.Vector(0, 0, 100), unreal.Rotator(0, 0, 0))
        nav.set_actor_label('NavMeshBoundsVolume')
        nav.set_actor_scale3d(unreal.Vector(HAB['lado'] / 200, HAB['lado'] / 200, 2.0))
        # Ya sobre la mesa virtual y de cara al jugador (el escaneo mira a +X, el jugador está en el origen)
        pos = unreal.Vector(HAB['mesa_x'], 0, HAB['mesa_alto'] + 0.5)
    else:
        pos = unreal.Vector(80, 0, 80)   # el gestor lo lleva a la mesa del simulador al cargar la escena
    rel = EAS.spawn_actor_from_class(unreal.load_class(None, cls_path('BP_Relieve')), pos, unreal.Rotator(0, 0, 180))
    rel.set_actor_label('Relieve')

    ficha = EAS.spawn_actor_from_class(unreal.load_class(None, cls_path('BP_FichaInfo')), unreal.Vector(80, 0, 120), unreal.Rotator(0, 0, 0))
    ficha.set_actor_label('FichaInfo')
    ficha.set_editor_property('Objetivo', rel)

    ges = EAS.spawn_actor_from_class(unreal.load_class(None, cls_path('BP_GestorMR')), unreal.Vector(0, 0, 0), unreal.Rotator(0, 0, 0))
    ges.set_actor_label('GestorMR')
    ges.set_editor_property('Relieve', rel)
    ges.set_editor_property('Spawner', sp)
    ges.set_editor_property('MostrarHabitacion', False)
    if hab:
        ges.set_editor_property('Habitacion', hab)
    # L_MR: habitación virtual siempre visible (decisión del usuario). L_MR_Simulador: MRUK.
    ges.set_editor_property('ForzarHabitacionVirtual', virtual)

    ws = world.get_world_settings()
    ws.set_editor_property('default_game_mode', unreal.load_class(None, cls_path('BP_GameModeMR')))
    unreal.EditorLoadingAndSavingUtils.save_current_level()
    log('nivel OK', mapa)


def build_level_simulador():
    build_level(MAP_SIM, virtual=False)
    # se deja abierto el principal
    unreal.EditorLoadingAndSavingUtils.load_map(MAP)


def main():
    steps = [limpiar, build_input, build_placeholder_mesh, build_material, build_relieve,
             build_pawn_gamemode, build_ficha, build_habitacion, build_gestor, build_level, build_level_simulador]
    for s in steps:
        try:
            s()
        except Exception:
            log('EXC in', s.__name__, traceback.format_exc())
    for n, gs in [('BP_Relieve', ['ColocarEn']), ('BP_XRPawnMR', ['EventGraph']), ('BP_GestorMR', ['EventGraph', 'ColocarSobreMesa', 'ConfigurarHabitacion', 'MirarAlJugador', 'PuntoDelanteDelJugador', 'UsarHabitacionVirtual', 'VerHabitacionVirtual', 'TrasCargar']), ('BP_FichaInfo', ['EventGraph'])]:
        try:
            b = unreal.load_asset(f'{ROOT}/{n}')
            for gname in gs:
                log('=====', n, gname)
                log(BT.read_graph_dsl(BT.get_graph(b, gname)))
        except Exception as e:  # noqa
            log('READ FAIL', n, e)
    log('---- DSL/compile errors:')
    for e in p6dsl.ERRORS:
        log(e)


if os.environ.get('P6_SOLO_INPUT'):
    build_input()
else:
    main()
open(os.path.join(TOOLS, 'build_p6.txt'), 'w', encoding='utf-8').write('\n'.join(LOG))
