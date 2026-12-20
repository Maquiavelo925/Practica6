"""Pasos 11.1-11.5 automáticos: importa el escaneo exportado de RealityScan y lo deja listo en SM_Relieve.

Entrada: la carpeta Practica6/Fotogrametria (la que se entrega en el repositorio) con
  - un .fbx (u .obj) con la malla optimizada (LOD0). Si hay ficheros *_LOD1.fbx, *_LOD2.fbx... se usan como LODs.
  - la textura de color (.png/.jpg/.tga) y el normal map (nombre con "normal" o terminado en "_n").
  - opcional: importar.json  {"escala": 1.0, "rotacion": [roll, pitch, yaw], "centrar": true}

Hace: importa sobre /Game/Fotogrametria/SM_Relieve (las referencias de BP_Relieve se conservan),
Nanite fuera, base en Z=0 y centrado en XY, texturas (normal map con Normalmap/sRGB off),
material M_Relieve (color + normal + roughness 0,7), 4 LODs (50/25/10 %) con screen size fijo,
colisión simple de caja y GrabComponent en el centro. Escribe un informe para el README.

Ejecutar:  powershell -File run.ps1 importar_relieve
"""
import glob
import json
import os
import traceback

import unreal

TOOLS = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.normpath(os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), 'Fotogrametria'))
ROOT = '/Game/Fotogrametria'
EAL = unreal.EditorAssetLibrary
AT = unreal.AssetToolsHelpers.get_asset_tools()
MEL = unreal.MaterialEditingLibrary
SMES = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem) or unreal.StaticMeshEditorSubsystem()
SUB = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
LOG = []

LODS = [(0.5, 0.27), (0.25, 0.12), (0.10, 0.05)]   # (% triángulos del LOD0, screen size)


def log(*a):
    s = ' '.join(str(x) for x in a)
    LOG.append(s)
    unreal.log(s)


def find_inputs():
    files = os.listdir(SRC)
    meshes = sorted(f for f in files if f.lower().endswith(('.fbx', '.obj')))
    reales = [f for f in meshes if 'provisional' not in f.lower()]
    meshes = reales or meshes   # la caja provisional solo se usa si aún no está el escaneo
    lod0 = [f for f in meshes if '_lod' not in f.lower()] or [f for f in meshes if '_lod0' in f.lower()]
    assert lod0, f'No hay ningún .fbx/.obj en {SRC}'
    lod0 = lod0[0]
    extra = sorted(f for f in meshes if '_lod' in f.lower() and '_lod0' not in f.lower())
    tex = sorted(f for f in files if f.lower().endswith(('.png', '.jpg', '.jpeg', '.tga')))
    normal = [f for f in tex if 'normal' in f.lower() or os.path.splitext(f)[0].lower().endswith('_n')]
    color = [f for f in tex if f not in normal]
    cfg = {}
    if os.path.exists(os.path.join(SRC, 'importar.json')):
        cfg = json.load(open(os.path.join(SRC, 'importar.json'), encoding='utf-8'))
    return lod0, extra, (color[0] if color else None), (normal[0] if normal else None), cfg


def import_mesh(fname, scale, rot, trans):
    t = unreal.AssetImportTask()
    t.filename = os.path.join(SRC, fname)
    t.destination_path = ROOT
    t.destination_name = 'SM_Relieve'
    t.automated = True
    t.replace_existing = True
    t.save = True
    o = unreal.FbxImportUI()
    o.import_mesh = True
    o.import_materials = False
    o.import_textures = False
    o.import_as_skeletal = False
    o.mesh_type_to_import = unreal.FBXImportType.FBXIT_STATIC_MESH
    d = o.static_mesh_import_data
    d.combine_meshes = True
    d.auto_generate_collision = False
    d.build_nanite = False
    d.generate_lightmap_u_vs = False
    d.import_mesh_lo_ds = True
    d.import_uniform_scale = scale
    d.import_rotation = unreal.Rotator(roll=rot[0], pitch=rot[1], yaw=rot[2])
    d.import_translation = trans
    t.options = o
    AT.import_asset_tasks([t])
    log('importado', fname, list(t.imported_object_paths))
    sm = unreal.load_asset(ROOT + '/SM_Relieve')
    assert isinstance(sm, unreal.StaticMesh), 'La importación no ha producido SM_Relieve'
    return sm


def import_texture(fname, name, normal):
    if not fname:
        return None
    t = unreal.AssetImportTask()
    t.filename = os.path.join(SRC, fname)
    t.destination_path = ROOT
    t.destination_name = name
    t.automated = True
    t.replace_existing = True
    t.save = True
    AT.import_asset_tasks([t])
    tex = unreal.load_asset(f'{ROOT}/{name}')
    if normal:
        tex.set_editor_property('compression_settings', unreal.TextureCompressionSettings.TC_NORMALMAP)
        tex.set_editor_property('srgb', False)
        tex.set_editor_property('lod_group', unreal.TextureGroup.TEXTUREGROUP_WORLD_NORMAL_MAP)
    tex.set_editor_property('max_texture_size', 2048)
    EAL.save_loaded_asset(tex)
    log('textura', name, fname, tex.blueprint_get_size_x(), 'x', tex.blueprint_get_size_y())
    return tex


def build_material(color, normal):
    path = ROOT + '/M_Relieve'
    m = unreal.load_asset(path) if EAL.does_asset_exist(path) else AT.create_asset('M_Relieve', ROOT, unreal.Material, unreal.MaterialFactoryNew())
    MEL.delete_all_material_expressions(m)
    if color:
        c = MEL.create_material_expression(m, unreal.MaterialExpressionTextureSample, -500, -100)
        c.set_editor_property('texture', color)
        MEL.connect_material_property(c, 'RGB', unreal.MaterialProperty.MP_BASE_COLOR)
    if normal:
        n = MEL.create_material_expression(m, unreal.MaterialExpressionTextureSample, -500, 250)
        n.set_editor_property('texture', normal)
        n.set_editor_property('sampler_type', unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL)
        MEL.connect_material_property(n, 'RGB', unreal.MaterialProperty.MP_NORMAL)
    r = MEL.create_material_expression(m, unreal.MaterialExpressionConstant, -300, 120)
    r.set_editor_property('r', 0.7)
    MEL.connect_material_property(r, '', unreal.MaterialProperty.MP_ROUGHNESS)
    MEL.recompile_material(m)
    EAL.save_loaded_asset(m)
    return m


def setup_lods(sm, extra):
    if extra:
        for i, f in enumerate(extra, start=1):
            SMES.import_lod(sm, i, os.path.join(SRC, f))
        log('LODs importados de fichero', extra)
    elif sm.get_num_lods() < 4:
        opts = unreal.StaticMeshReductionOptions()
        opts.set_editor_property('auto_compute_lod_screen_size', False)
        opts.set_editor_property('reduction_settings', [unreal.StaticMeshReductionSettings(percent_triangles=1.0, screen_size=1.0)] + [
            unreal.StaticMeshReductionSettings(percent_triangles=p, screen_size=s) for p, s in LODS])
        SMES.set_lods(sm, opts)
    # screen sizes fijos (LOD0 hasta ~1 m, la distancia de una mesa)
    try:
        SMES.set_lod_screen_sizes(sm, [1.0] + [s for _, s in LODS][:sm.get_num_lods() - 1])
    except Exception as e:  # noqa
        log('screen sizes (ajustar a mano si hace falta):', e)


def setup_collision(sm):
    SMES.remove_collisions(sm)
    SMES.add_simple_collisions(sm, unreal.ScriptCollisionShapeType.BOX)
    bs = sm.get_editor_property('body_setup')
    bs.set_editor_property('collision_trace_flag', unreal.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX)
    sm.set_editor_property('body_setup', bs)


def centrar_grab(sm):
    bp = unreal.load_asset(ROOT + '/BP_Relieve')
    if not bp:
        return
    for h in SUB.k2_gather_subobject_data_for_blueprint(bp):
        o = unreal.SubobjectDataBlueprintFunctionLibrary.get_object(SUB.k2_find_subobject_data_from_handle(h))
        if o and o.get_name().startswith('GrabComponent'):
            o.set_editor_property('relative_location', sm.get_bounds().origin)
    unreal.BlueprintEditorLibrary.compile_blueprint(bp)
    EAL.save_loaded_asset(bp)


def main():
    lod0, extra, color_f, normal_f, cfg = find_inputs()
    log('entrada', SRC, '| malla', lod0, '| LODs', extra, '| color', color_f, '| normal', normal_f, '| cfg', cfg)
    scale = float(cfg.get('escala', 1.0))
    rot = cfg.get('rotacion', [0, 0, 0])
    sm = import_mesh(lod0, scale, rot, unreal.Vector(0, 0, 0))
    bb = sm.get_bounding_box()
    # Segunda pasada: base apoyada en Z=0 y (opcional) centrado en XY
    cx = (bb.min.x + bb.max.x) / 2 if cfg.get('centrar', True) else 0.0
    cy = (bb.min.y + bb.max.y) / 2 if cfg.get('centrar', True) else 0.0
    if abs(bb.min.z) > 0.05 or abs(cx) > 0.05 or abs(cy) > 0.05:
        sm = import_mesh(lod0, scale, rot, unreal.Vector(-cx, -cy, -bb.min.z))
    EAL.remove_metadata_tag(sm, 'P6Provisional')
    ns = sm.get_editor_property('nanite_settings')
    ns.set_editor_property('enabled', False)
    sm.set_editor_property('nanite_settings', ns)

    color = import_texture(color_f, 'T_Relieve_Color', False)
    normal = import_texture(normal_f, 'T_Relieve_Normal', True)
    m = build_material(color, normal)
    sm.set_material(0, m)
    setup_lods(sm, extra)
    setup_collision(sm)
    EAL.save_loaded_asset(sm)
    centrar_grab(sm)

    bb = sm.get_bounding_box()
    size = bb.max - bb.min
    log('')
    log('==== INFORME PARA EL README ====')
    log(f'Tamaño en Unreal (Approx Size): {size.x:.1f} x {size.y:.1f} x {size.z:.1f} cm   (escala de importación {scale})')
    log(f'Base: Z min = {bb.min.z:.2f} cm')
    for i in range(sm.get_num_lods()):
        log(f'LOD{i}: {sm.get_num_triangles(i)} triángulos')
    for t in (color, normal):
        if t:
            log(f'{t.get_name()}: {t.blueprint_get_size_x()} x {t.blueprint_get_size_y()}')
    if sm.get_num_triangles(0) > 50000:
        log('AVISO: el LOD0 supera el presupuesto de 50.000 triángulos')
    log('Si el tamaño no coincide con la medida real, pon "escala" en Fotogrametria/importar.json y vuelve a ejecutar.')


try:
    main()
except Exception:
    log(traceback.format_exc())
open(os.path.join(TOOLS, 'importar_relieve.txt'), 'w', encoding='utf-8').write('\n'.join(LOG))
