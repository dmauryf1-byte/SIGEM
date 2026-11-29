// Íconos de línea del prototipo de Figma (familia Feather).
// Se dibujan con createElementNS (nunca con innerHTML) para cumplir AGENTS.md §5.7.
const SVG_NS = 'http://www.w3.org/2000/svg';

// ─── Lista de íconos ────────────────────────────────────────────────────────
// Cada ícono es una lista de figuras SVG: [etiqueta, atributos]
const SHAPES = {
  home: [
    ['path', { d: 'M3 9l9-7 9 7v11a2 2 0 01-2 2H5a2 2 0 01-2-2z' }],
    ['polyline', { points: '9 22 9 12 15 12 15 22' }],
  ],
  users: [
    ['path', { d: 'M17 21v-2a4 4 0 00-4-4H5a4 4 0 00-4 4v2' }],
    ['circle', { cx: 9, cy: 7, r: 4 }],
    ['path', { d: 'M23 21v-2a4 4 0 00-3-3.87' }],
    ['path', { d: 'M16 3.13a4 4 0 010 7.75' }],
  ],
  box: [
    [
      'path',
      {
        d: 'M21 16V8a2 2 0 00-1-1.73l-7-4a2 2 0 00-2 0l-7 4A2 2 0 003 8v8a2 2 0 001 1.73l7 4a2 2 0 002 0l7-4A2 2 0 0021 16z',
      },
    ],
    ['polyline', { points: '3.27 6.96 12 12.01 20.73 6.96' }],
    ['line', { x1: 12, y1: 22.08, x2: 12, y2: 12 }],
  ],
  userCheck: [
    ['path', { d: 'M16 21v-2a4 4 0 00-4-4H5a4 4 0 00-4 4v2' }],
    ['circle', { cx: 8.5, cy: 7, r: 4 }],
    ['polyline', { points: '17 11 19 13 23 9' }],
  ],
  // No está en el prototipo: Feather "truck" para Proveedores (DESIGN.md §4)
  truck: [
    ['rect', { x: 1, y: 3, width: 15, height: 13 }],
    ['polygon', { points: '16 8 20 8 23 11 23 16 16 16 16 8' }],
    ['circle', { cx: 5.5, cy: 18.5, r: 2.5 }],
    ['circle', { cx: 18.5, cy: 18.5, r: 2.5 }],
  ],
  fileText: [
    ['path', { d: 'M14 2H6a2 2 0 00-2 2v16a2 2 0 002 2h12a2 2 0 002-2V8z' }],
    ['polyline', { points: '14 2 14 8 20 8' }],
    ['line', { x1: 16, y1: 13, x2: 8, y2: 13 }],
    ['line', { x1: 16, y1: 17, x2: 8, y2: 17 }],
    ['polyline', { points: '10 9 9 9 8 9' }],
  ],
  creditCard: [
    ['rect', { x: 1, y: 4, width: 22, height: 16, rx: 2, ry: 2 }],
    ['line', { x1: 1, y1: 10, x2: 23, y2: 10 }],
  ],
  barChart: [
    ['line', { x1: 18, y1: 20, x2: 18, y2: 10 }],
    ['line', { x1: 12, y1: 20, x2: 12, y2: 4 }],
    ['line', { x1: 6, y1: 20, x2: 6, y2: 14 }],
  ],
  shield: [['path', { d: 'M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z' }]],
  logOut: [
    ['path', { d: 'M9 21H5a2 2 0 01-2-2V5a2 2 0 012-2h4' }],
    ['polyline', { points: '16 17 21 12 16 7' }],
    ['line', { x1: 21, y1: 12, x2: 9, y2: 12 }],
  ],
  bell: [
    ['path', { d: 'M18 8A6 6 0 006 8c0 7-3 9-3 9h18s-3-2-3-9' }],
    ['path', { d: 'M13.73 21a2 2 0 01-3.46 0' }],
  ],
  // Botones de la barra superior ("+ Nuevo…", "Descargar PDF")
  plus: [
    ['line', { x1: 12, y1: 5, x2: 12, y2: 19 }],
    ['line', { x1: 5, y1: 12, x2: 19, y2: 12 }],
  ],
  download: [
    ['path', { d: 'M21 15v4a2 2 0 01-2 2H5a2 2 0 01-2-2v-4' }],
    ['polyline', { points: '7 10 12 15 17 10' }],
    ['line', { x1: 12, y1: 15, x2: 12, y2: 3 }],
  ],
  // Acciones de las filas de las tablas: ver, editar, desactivar y activar
  eye: [
    ['path', { d: 'M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z' }],
    ['circle', { cx: 12, cy: 12, r: 3 }],
  ],
  edit: [
    ['path', { d: 'M11 4H4a2 2 0 00-2 2v14a2 2 0 002 2h14a2 2 0 002-2v-7' }],
    ['path', { d: 'M18.5 2.5a2.121 2.121 0 013 3L12 15l-4 1 1-4 9.5-9.5z' }],
  ],
  slash: [
    ['circle', { cx: 12, cy: 12, r: 10 }],
    ['line', { x1: 4.93, y1: 4.93, x2: 19.07, y2: 19.07 }],
  ],
  checkCircle: [
    ['path', { d: 'M22 11.08V12a10 10 0 11-5.93-9.14' }],
    ['polyline', { points: '22 4 12 14.01 9 11.01' }],
  ],
  // Ventana de confirmación
  alertTriangle: [
    [
      'path',
      {
        d: 'M10.29 3.86L1.82 18a2 2 0 001.71 3h16.94a2 2 0 001.71-3L13.71 3.86a2 2 0 00-3.42 0z',
      },
    ],
    ['line', { x1: 12, y1: 9, x2: 12, y2: 13 }],
    ['line', { x1: 12, y1: 17, x2: 12.01, y2: 17 }],
  ],
};

// ─── Crear un ícono ─────────────────────────────────────────────────────────
// Ejemplo: icon('home') devuelve un <svg> de 18 px listo para meter en un botón
export function icon(name, size = 18) {
  const svg = document.createElementNS(SVG_NS, 'svg');
  const attrs = {
    width: size,
    height: size,
    viewBox: '0 0 24 24',
    fill: 'none',
    stroke: 'currentColor',
    'stroke-width': 2,
    'stroke-linecap': 'round',
    'stroke-linejoin': 'round',
    'aria-hidden': 'true',
  };
  for (const [key, value] of Object.entries(attrs)) svg.setAttribute(key, value);
  for (const [tag, shapeAttrs] of SHAPES[name]) {
    const shape = document.createElementNS(SVG_NS, tag);
    for (const [key, value] of Object.entries(shapeAttrs)) shape.setAttribute(key, value);
    svg.append(shape);
  }
  return svg;
}
