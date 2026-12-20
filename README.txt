# Práctica 6 · Fotogrametría y Realidad Mixta con Meta XR (UE 5.8)

Un peluche de Jack-Jack de Los Increíbles escaneado por fotogrametría en RealityScan, optimizado para VR y colocado sobre una mesa con física y passthrough. Hay dos escenarios: una habitación virtual propia
del proyecto siempre visible y la habitación sintética del Meta XR Simulator, cargada con MR Utility Kit.

Malla optimizada desde cuatro lados y desde abajo. Capturas/render_optimizada_5vistas.png


# Objeto escaneado

- Objeto: peluche de Jack-Jack sentado, sobre una mesa blanca.
- Fotos: 114 fotografías (Ultima versión) de 4080 × 3060 con el móvil, en tres alturas alrededor del peluche. Vuelta alta, vuelta a la altura del pecho y primeros planos de la cara. RealityScan alineó 112 de 114.
- Fotos y malla original almacenados en el proyecto. Carpetas JackJack y Fotogrametría-Fotos.
- Referencia de escala: altura del peluche es de 34 cm.

# Tabla del asset

| Malla | Triángulos | Textura de color | Normal map |
|---|---|---|---|
| Original (RealityScan, *Normal Detail*) | 3.884.734 | — (sin texturizar; se texturizó la simplificada) | — |
| Simplificada en RealityScan ("Jack50k") | 49.998 | 8192 × 8192 | — |
| **LOD0** (sin la mesa) | **33.991** | 4096 × 4096 (`T_Relieve_Color`) | — |
| LOD1 (50 %) | 16.995 | compartida | — |
| LOD2 (25 %) | 8.498 | compartida | — |
| LOD3 (10 %) | 3.399 | compartida | — |

#Aclaración
Al pesar mucho, he tenido que hacer varios intentos de subir el proyecto, sin querer he eliminado al completo la carpeta. Creo que he recuperado todo, pero puede que algún pequeño objeto no lo haya recuperado.
Disculpa las molestias. 
