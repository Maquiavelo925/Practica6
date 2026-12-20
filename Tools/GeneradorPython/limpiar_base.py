"""Quita la mesa del OBJ de RealityScan, nivela el modelo con la mesa y lo escala a la altura real.
uso: limpiar_base.py entrada.obj salida.obj altura_cm
Resultado en cm, Z arriba, base en Z=0, centrado en XY (ejes de Unreal)."""
import sys, numpy as np

src, dst, altura = sys.argv[1], sys.argv[2], float(sys.argv[3])
V, T, F, FT, head = [], [], [], [], []
for l in open(src):
    if l.startswith('v '): V.append([float(x) for x in l.split()[1:4]])
    elif l.startswith('vt '): T.append(l)
    elif l.startswith('f '):
        p = [t.split('/') for t in l.split()[1:4]]
        F.append([int(a[0]) - 1 for a in p]); FT.append([int(a[1]) - 1 for a in p])
    elif l.startswith(('mtllib', 'usemtl')): head.append(l)
V = np.array(V); F = np.array(F); FT = np.array(FT)

# 1) plano de la mesa: RANSAC sobre caras casi horizontales de la zona baja
c = V[F].mean(1)
n = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-12
zmin = V[:, 2].min()
cand = c[(np.abs(n[:, 2]) > 0.8) & (c[:, 2] < zmin + 2.0)]
rng = np.random.default_rng(1)
best, bestN = None, -1
for _ in range(3000):
    a, b, d = cand[rng.choice(len(cand), 3, replace=False)]
    nn = np.cross(b - a, d - a)
    if np.linalg.norm(nn) < 1e-9: continue
    nn /= np.linalg.norm(nn)
    if nn[2] < 0: nn = -nn
    if nn[2] < 0.9: continue
    inl = np.abs((cand - a) @ nn) < 0.06
    if inl.sum() > bestN: bestN, best = inl.sum(), (a, nn)
a, nn = best
P = cand[np.abs((cand - a) @ nn) < 0.06]
cen = P.mean(0); _, _, vt = np.linalg.svd(P - cen); nn = vt[2] * np.sign(vt[2][2])
print('mesa: inliers', bestN, 'normal', nn.round(4), 'inclinacion', np.degrees(np.arccos(nn[2])).round(2), 'grados')

# 2) rotar para que la normal de la mesa sea +Z
z = nn; x = np.cross([0, 1, 0], z); x /= np.linalg.norm(x); y = np.cross(z, x)
R = np.stack([x, y, z])
V2 = (V - cen) @ R.T          # mesa en Z=0

# 3) quitar todo lo que esté a <= eps sobre la mesa y las piezas sueltas
eps = 0.12
keepF = V2[F][:, :, 2].min(1) > eps
F2, FT2 = F[keepF], FT[keepF]
# componente conexa mayor
par = np.arange(len(V2))
def find(i):
    while par[i] != i:
        par[i] = par[par[i]]; i = par[i]
    return i
for f in F2:
    r0 = find(f[0])
    for v in f[1:]:
        r = find(v)
        if r != r0: par[r] = r0
roots = np.array([find(f[0]) for f in F2])
vals, cnt = np.unique(roots, return_counts=True)
main = vals[cnt.argmax()]
k = roots == main
print('caras: original', len(F), 'sin mesa', len(F2), 'componente principal', k.sum())
F2, FT2 = F2[k], FT2[k]

# 4) escalar a la altura real, base a Z=0, centrado en XY. RealityScan es Z arriba y dextrógiro;
#    el importador de Unreal (FBX SDK) lee el OBJ tal cual, Z arriba, e invierte Y al pasar a su sistema levógiro.
used = np.unique(F2)
lo, hi = V2[used].min(0), V2[used].max(0)
s = altura / (hi[2] - lo[2])
V3 = (V2 - [(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, lo[2]]) * s
print('escala', round(s, 4), 'cm/unidad; tamaño final cm', ((hi - lo) * s).round(1))

idx = -np.ones(len(V3), int); idx[used] = np.arange(len(used)) + 1
tu = np.unique(FT2); tidx = -np.ones(len(T), int); tidx[tu] = np.arange(len(tu)) + 1
with open(dst, 'w') as o:
    o.write('# JackJack escaneado con RealityScan, limpiado y escalado a %.1f cm\n' % altura)
    for l in head:
        if l.startswith('mtllib'): o.write(l)
    for v in V3[used]: o.write('v %.5f %.5f %.5f\n' % (v[0], v[1], v[2]))
    for t in tu: o.write(T[t])
    for l in head:
        if l.startswith('usemtl'): o.write(l)
    for f, ft in zip(F2, FT2):
        o.write('f %d/%d %d/%d %d/%d\n' % (idx[f[0]], tidx[ft[0]], idx[f[1]], tidx[ft[1]], idx[f[2]], tidx[ft[2]]))
