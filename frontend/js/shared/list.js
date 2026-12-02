// Piezas de las pantallas de lista (clientes, productos, vendedores, proveedores…):
// badge de estado, botones de cada fila, tabla, paginación y espera del buscador.
// Todo se pinta con createElement + textContent, nunca con innerHTML (AGENTS.md §5.7).
import { icon } from './icons.js';

// Crea un elemento con su clase y (opcional) su texto
function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

// ─── Badges ─────────────────────────────────────────────────────────────────
// color: green | red | yellow | blue | gray | purple (DESIGN.md §1)
export function badge(text, color) {
  return el('span', `badge badge-${color}`, text);
}

// Estado de un registro: Activo en verde, Inactivo en gris
export function statusBadge(isActive) {
  return isActive ? badge('Activo', 'green') : badge('Inactivo', 'gray');
}

// ─── Celdas comunes ─────────────────────────────────────────────────────────
// Texto en negrita para la primera columna (nombre o razón social)
export function strongCell(text) {
  return el('span', 'cell-strong', text);
}

// Documento abreviado para la tabla: "Cédula de ciudadanía" + "1020" → "CC 1020"
const DOCUMENT_SHORT = {
  NIT: 'NIT',
  'Cédula de ciudadanía': 'CC',
  'Cédula de extranjería': 'CE',
  Pasaporte: 'PA',
};
export function documentLabel(type, number) {
  return `${DOCUMENT_SHORT[type] ?? type} ${number}`;
}

// Dinero para mostrar: "$28.500" (separador de miles es-CO, sin decimales; DESIGN.md §3).
// Solo para mostrar: los cálculos con dinero los hace siempre el backend (AGENTS.md §3.5).
export function money(value) {
  return `$${Number(value).toLocaleString('es-CO', { maximumFractionDigits: 0 })}`;
}

// ─── Botón de ícono de una fila (Ver, Editar, Desactivar…) ─────────────────
// tone: 'danger' (rojo) o 'success' (verde). label es lo que lee un lector de pantalla.
export function iconButton({ icon: name, label, onClick, tone }) {
  const button = el('button', tone ? `btn-icon ${tone}` : 'btn-icon');
  button.type = 'button';
  button.title = label; // aparece al pasar el mouse
  button.setAttribute('aria-label', label);
  button.append(icon(name, 14));
  button.addEventListener('click', onClick);
  return button;
}

// ─── Filas de la tabla ──────────────────────────────────────────────────────
// columns es una lista de funciones: cada una recibe el registro y devuelve el contenido
// de su celda (texto, un nodo o una lista de nodos).
export function renderRows(tbody, items, columns, emptyText) {
  if (items.length === 0) {
    const cell = el('td', '', emptyText);
    cell.colSpan = columns.length;
    const row = el('tr', 'empty-row');
    row.append(cell);
    tbody.replaceChildren(row);
    return;
  }
  const rows = items.map((item) => {
    const row = el('tr');
    for (const column of columns) {
      const content = column(item);
      const cell = el('td');
      // append con un texto lo convierte en nodo de texto: nunca se interpreta como HTML
      cell.append(...(Array.isArray(content) ? content : [content]));
      row.append(cell);
    }
    return row;
  });
  tbody.replaceChildren(...rows);
}

// ─── Paginación ─────────────────────────────────────────────────────────────
// Pie de la tabla: "Mostrando 21–40 de 57" y botones Anterior / Siguiente.
// onPage(número) se llama con la página a la que hay que ir.
export function renderPager(container, { page, size, total }, onPage) {
  container.hidden = total === 0;
  if (total === 0) return;
  const from = (page - 1) * size + 1;
  const to = Math.min(page * size, total);
  const lastPage = Math.ceil(total / size);

  const info = el('span', 'pager-info', `Mostrando ${from}–${to} de ${total}`);
  const prev = el('button', 'btn-secondary pager-btn', 'Anterior');
  prev.type = 'button';
  prev.disabled = page <= 1;
  prev.addEventListener('click', () => onPage(page - 1));
  const next = el('button', 'btn-secondary pager-btn', 'Siguiente');
  next.type = 'button';
  next.disabled = page >= lastPage;
  next.addEventListener('click', () => onPage(page + 1));

  container.replaceChildren(info, prev, next);
}

// ─── Espera del buscador ────────────────────────────────────────────────────
// Llama a fn solo cuando la persona deja de escribir `ms` milisegundos,
// para no pedirle al backend una búsqueda por cada tecla.
export function debounce(fn, ms) {
  let timer;
  return (...args) => {
    clearTimeout(timer);
    timer = setTimeout(() => fn(...args), ms);
  };
}
