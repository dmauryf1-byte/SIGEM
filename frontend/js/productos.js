// Pantalla de productos (productos.html): inventario con IVA por producto y ajustes de stock.
// Habla con /api/v1/products (SIGEM-006). Lo común de las pantallas de lista está en
// shared/crud.js; aquí va lo propio: lista de proveedores, stock con colores, ajuste de stock
// con motivo y últimos movimientos en el detalle.
import { apiFetch } from './shared/api.js';
import { startCrudScreen } from './shared/crud.js';
import { iconButton, money, strongCell } from './shared/list.js';
import {
  clearForm,
  closeModal,
  openModal,
  readForm,
  setupForm,
  showAlert,
  showServerErrors,
} from './shared/ui.js';

const API = '/api/v1/products';
const ADMIN_ROLE = 'Administrador';
const isAdmin = (user) => user.role === ADMIN_ROLE;
const LOW_STOCK = 5; // hasta 5 unidades se muestra "bajo" en ámbar (prototipo de Figma)

const form = document.getElementById('form-producto');
const supplierSelect = form.elements.supplier_id;
const stockGroup = document.getElementById('grupo-stock');
const stockInput = form.elements.stock;

// ─── Celda de stock con color ───────────────────────────────────────────────
// 0 = rojo + "Sin stock" · 1 a 5 = ámbar + "bajo" · más = verde
function stockCell(stock) {
  const box = document.createElement('span');
  const value = document.createElement('span');
  value.className = stock === 0 ? 'stock-out' : stock <= LOW_STOCK ? 'stock-low' : 'stock-ok';
  value.textContent = stock;
  box.append(value);
  if (stock <= LOW_STOCK) {
    const note = document.createElement('span');
    note.className = stock === 0 ? 'badge badge-red stock-note' : 'stock-low stock-note';
    note.textContent = stock === 0 ? 'Sin stock' : 'bajo';
    box.append(note);
  }
  return box;
}

// ─── Lista de proveedores del formulario ────────────────────────────────────
// Solo los activos. Al editar, si el producto tiene un proveedor ya inactivo, se agrega
// también (el backend permite conservarlo, no asignarlo de nuevo).
async function loadSuppliers(item) {
  const options = [];
  // La API entrega de a 100 como máximo: se piden páginas hasta tenerlos todos
  for (let page = 1; ; page += 1) {
    const response = await apiFetch(`/api/v1/suppliers?status=active&size=100&page=${page}`);
    if (!response.ok) break;
    const { items, total } = await response.json();
    for (const supplier of items) options.push([supplier.id, supplier.business_name]);
    if (items.length === 0 || page * 100 >= total) break;
  }
  if (item && !options.some(([id]) => id === item.supplier_id)) {
    options.push([item.supplier_id, `${item.supplier_name} (inactivo)`]);
  }

  const placeholder = document.createElement('option');
  placeholder.value = '';
  placeholder.textContent = options.length
    ? 'Seleccionar...'
    : 'Primero registra un proveedor activo';
  supplierSelect.replaceChildren(
    placeholder,
    ...options.map(([id, name]) => {
      const option = document.createElement('option');
      option.value = String(id);
      option.textContent = name;
      return option;
    }),
  );
}

// ─── Pantalla ───────────────────────────────────────────────────────────────
await startCrudScreen({
  api: API,
  current: 'productos',
  title: 'Productos',
  noun: { one: 'producto', many: 'productos', article: 'el' },
  nameOf: (p) => p.name,
  // Nombre · Proveedor · Precio de venta · IVA · Stock (+ Estado y Acciones)
  columns: [
    (p) => strongCell(p.name),
    (p) => p.supplier_name,
    (p) => money(p.sale_price),
    (p) => `${p.vat_rate} %`,
    (p) => stockCell(p.stock),
  ],
  details: (p) => [
    ['Nombre', p.name],
    ['Proveedor', p.supplier_name],
    ['Precio de compra', money(p.purchase_price)],
    ['Precio de venta', money(p.sale_price)],
    ['IVA', `${p.vat_rate} %`],
    ['Stock', String(p.stock)],
  ],
  modal: 'modal-producto',
  form: 'form-producto',
  canEdit: isAdmin,
  canToggle: isAdmin,

  // El stock inicial solo se escribe al crear; después cambia únicamente con "Ajustar stock"
  onFormOpen: async (item) => {
    await loadSuppliers(item);
    stockGroup.hidden = Boolean(item);
    stockInput.required = !item;
  },
  toForm: (p) => ({
    name: p.name,
    supplier_id: String(p.supplier_id),
    purchase_price: Number(p.purchase_price),
    sale_price: Number(p.sale_price),
    vat_rate: String(p.vat_rate),
  }),
  // Los montos viajan como texto (el backend los guarda exactos en DECIMAL); los ids y el
  // IVA como números. Al editar no se envía stock.
  toPayload: (values, editing) => {
    const body = {
      name: values.name,
      supplier_id: Number(values.supplier_id),
      purchase_price: values.purchase_price,
      sale_price: values.sale_price,
      vat_rate: Number(values.vat_rate),
    };
    if (!editing) body.stock = Number(values.stock);
    return body;
  },

  // Botón "Ajustar stock" en cada fila, solo para el Administrador
  extraActions: (p, reload, user) =>
    isAdmin(user)
      ? [
          iconButton({
            icon: 'box',
            label: `Ajustar stock de ${p.name}`,
            onClick: () => openAdjust(p, reload),
          }),
        ]
      : [],

  // En el detalle: los últimos 5 movimientos de stock
  onDetail: async (p) => {
    const response = await apiFetch(`${API}/${p.id}/stock-movements?size=5`);
    if (!response.ok) return null;
    const { items } = await response.json();
    return movementsList(items);
  },
});

// ─── Últimos movimientos (detalle) ──────────────────────────────────────────
function movementsList(items) {
  const section = document.createElement('section');
  section.className = 'movements';
  const title = document.createElement('h3');
  title.className = 'movements-title';
  title.textContent = 'Últimos movimientos de stock';
  section.append(title);

  if (items.length === 0) {
    const empty = document.createElement('p');
    empty.className = 'movements-empty';
    empty.textContent = 'Sin movimientos todavía';
    section.append(empty);
    return section;
  }
  const list = document.createElement('ul');
  list.className = 'movements-list';
  for (const m of items) {
    const row = document.createElement('li');
    const amount = document.createElement('span');
    amount.className = m.quantity > 0 ? 'movement-in' : 'movement-out';
    amount.textContent = m.quantity > 0 ? `+${m.quantity}` : String(m.quantity);
    const text = document.createElement('span');
    const date = new Date(`${m.created_at}Z`).toLocaleString('es-CO'); // la API guarda UTC
    text.textContent = `${m.reason} · queda ${m.resulting_stock} · ${m.user_name} · ${date}`;
    row.append(amount, text);
    list.append(row);
  }
  section.append(list);
  return section;
}

// ─── Ajustar stock ──────────────────────────────────────────────────────────
const adjustForm = document.getElementById('form-ajuste');
const adjustAlert = document.getElementById('ajuste-alert');
let adjusting = null; // { product, reload }

function openAdjust(product, reload) {
  adjusting = { product, reload };
  clearForm(adjustForm);
  adjustAlert.hidden = true;
  document.getElementById('ajuste-actual').textContent =
    `${product.name}: hay ${product.stock} unidades.`;
  openModal('modal-ajuste');
}

setupForm(adjustForm, async () => {
  const { product, reload } = adjusting;
  const values = readForm(adjustForm);
  const response = await apiFetch(`${API}/${product.id}/stock-adjustments`, {
    method: 'POST',
    json: { quantity: Number(values.quantity), reason: values.reason },
  });
  if (!response.ok) {
    const errors = await response
      .json()
      .then((body) => body.errors ?? [])
      .catch(() => []);
    const leftover = showServerErrors(adjustForm, errors);
    if (leftover.length || errors.length === 0) {
      adjustAlert.textContent = leftover[0] ?? 'Ocurrió un error inesperado. Intenta de nuevo.';
      adjustAlert.hidden = false;
    }
    return;
  }
  const saved = await response.json();
  closeModal(adjustForm.closest('.modal-overlay'));
  showAlert(`Stock de "${saved.name}" ajustado: ahora hay ${saved.stock} unidades`, 'success');
  reload();
});
