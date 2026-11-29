// Pantalla de clientes (clientes.html): listado, búsqueda, crear, ver, editar y desactivar.
// Habla con la API /api/v1/customers (SIGEM-005). Todo dato del servidor se pinta con
// textContent (AGENTS.md §5.7).
import { apiFetch, errorMessage } from './shared/api.js';
import { debounce, iconButton, renderPager, renderRows, statusBadge } from './shared/list.js';
import { startPage } from './shared/page.js';
import {
  clearForm,
  closeModal,
  confirmDialog,
  fillForm,
  openModal,
  readForm,
  renderDetails,
  setupForm,
  showAlert,
  showServerErrors,
} from './shared/ui.js';

const API = '/api/v1/customers';
const PAGE_SIZE = 20;
const ADMIN_ROLE = 'Administrador';

// Abreviatura del tipo de documento para la columna "Documento" (ej. "NIT 900123456-1")
const DOCUMENT_SHORT = {
  NIT: 'NIT',
  'Cédula de ciudadanía': 'CC',
  'Cédula de extranjería': 'CE',
  Pasaporte: 'PA',
};

// ─── Iniciar la pantalla ────────────────────────────────────────────────────
// El botón "Nuevo cliente" abre el formulario vacío (lo conectamos más abajo)
const user = await startPage({
  current: 'clientes',
  title: 'Clientes',
  subtitle: 'Clientes registrados',
  actions: [{ id: 'btn-nuevo-cliente', label: 'Nuevo cliente', icon: 'plus' }],
});

// Elementos de la página que usamos varias veces
const tbody = document.getElementById('tabla-clientes');
const pager = document.getElementById('paginacion');
const search = document.getElementById('buscar');
const form = document.getElementById('form-cliente');
const formAlert = document.getElementById('form-cliente-alert');
const formTitle = document.getElementById('modal-cliente-title');

// Estado de la pantalla: qué página, qué búsqueda y qué filtro se están viendo
const state = { page: 1, q: '', status: '' };
// Cliente que se está editando (null = se está creando uno nuevo)
let editing = null;

// ─── Cargar el listado ──────────────────────────────────────────────────────
async function load() {
  const params = new URLSearchParams({ page: state.page, size: PAGE_SIZE });
  if (state.q) params.set('q', state.q);
  if (state.status) params.set('status', state.status);

  const response = await apiFetch(`${API}?${params}`);
  if (!response.ok) {
    showAlert(await errorMessage(response), 'error');
    return;
  }
  const data = await response.json();

  // Si borraron/filtraron y la página quedó vacía, volvemos a la última que tenga datos
  const lastPage = Math.max(1, Math.ceil(data.total / PAGE_SIZE));
  if (state.page > lastPage) {
    state.page = lastPage;
    return load();
  }

  const empty = state.q || state.status ? 'No se encontraron clientes' : 'Aún no hay clientes';
  renderRows(tbody, data.items, COLUMNS, empty);
  renderPager(pager, data, (page) => {
    state.page = page;
    load();
  });
  updateSubtitle(state.q || state.status ? null : data.total);
}

// Subtítulo de la barra superior: "N clientes registrados" (total sin filtros).
// Si hay un filtro puesto, el total de la página no sirve y se pide aparte.
async function updateSubtitle(knownTotal) {
  let total = knownTotal;
  if (total === null) {
    const response = await apiFetch(`${API}?page=1&size=1`);
    if (!response.ok) return;
    ({ total } = await response.json());
  }
  const subtitle = document.querySelector('.topbar-subtitle');
  if (subtitle)
    subtitle.textContent = total === 1 ? '1 cliente registrado' : `${total} clientes registrados`;
}

// ─── Columnas de la tabla ───────────────────────────────────────────────────
// Cada función recibe un cliente y devuelve lo que va en su celda
const COLUMNS = [
  (c) => {
    const name = document.createElement('span');
    name.className = 'cell-strong';
    name.textContent = c.name;
    return name;
  },
  (c) => `${DOCUMENT_SHORT[c.document_type] ?? c.document_type} ${c.document_number}`,
  (c) => c.phone,
  (c) => c.address,
  (c) => c.city ?? '—',
  (c) => statusBadge(c.is_active),
  (c) => rowActions(c),
];

// Botones de cada fila. Desactivar/Activar solo los ve el Administrador
// (es solo la vista: el backend también lo valida, AGENTS.md §4)
function rowActions(customer) {
  const box = document.createElement('div');
  box.className = 'row-actions';
  box.append(
    iconButton({ icon: 'eye', label: `Ver ${customer.name}`, onClick: () => showDetail(customer) }),
    iconButton({
      icon: 'edit',
      label: `Editar ${customer.name}`,
      onClick: () => openEdit(customer),
    }),
  );
  if (user?.role === ADMIN_ROLE) {
    box.append(
      customer.is_active
        ? iconButton({
            icon: 'slash',
            label: `Desactivar ${customer.name}`,
            tone: 'danger',
            onClick: () => toggleActive(customer),
          })
        : iconButton({
            icon: 'checkCircle',
            label: `Activar ${customer.name}`,
            tone: 'success',
            onClick: () => toggleActive(customer),
          }),
    );
  }
  return box;
}

// ─── Ver detalle ────────────────────────────────────────────────────────────
function showDetail(c) {
  renderDetails(document.getElementById('detalle-cliente'), [
    ['Nombre', c.name],
    ['Documento', `${c.document_type} ${c.document_number}`],
    ['Razón social', c.business_name],
    ['Teléfono', c.phone],
    ['Dirección', c.address],
    ['Ciudad', c.city],
    ['Estado', statusBadge(c.is_active)],
  ]);
  openModal('modal-detalle');
}

// ─── Crear y editar (el mismo formulario) ──────────────────────────────────
function openNew() {
  editing = null;
  formTitle.textContent = 'Nuevo cliente';
  clearForm(form);
  formAlert.hidden = true;
  openModal('modal-cliente');
}

function openEdit(customer) {
  editing = customer;
  formTitle.textContent = 'Editar cliente';
  clearForm(form);
  formAlert.hidden = true;
  fillForm(form, customer);
  openModal('modal-cliente');
}

// Al enviar: primero valida en el navegador (setupForm) y luego el backend decide
setupForm(form, async () => {
  formAlert.hidden = true;
  const response = await apiFetch(editing ? `${API}/${editing.id}` : API, {
    method: editing ? 'PUT' : 'POST',
    json: readForm(form),
  });

  if (!response.ok) {
    // Errores del backend: cada uno debajo de su campo; los generales en el aviso del modal
    const errors = await response
      .json()
      .then((body) => body.errors ?? [])
      .catch(() => []);
    const leftover = showServerErrors(form, errors);
    if (leftover.length || errors.length === 0) {
      formAlert.textContent = leftover[0] ?? 'Ocurrió un error inesperado. Intenta de nuevo.';
      formAlert.hidden = false;
    }
    return;
  }

  const saved = await response.json();
  closeModal(form.closest('.modal-overlay'));
  showAlert(
    editing ? `Cliente "${saved.name}" actualizado` : `Cliente "${saved.name}" registrado`,
    'success',
  );
  load();
});

// ─── Desactivar / activar ───────────────────────────────────────────────────
async function toggleActive(customer) {
  const deactivate = customer.is_active;
  if (deactivate) {
    const ok = await confirmDialog({
      message: `¿Desactivar al cliente "${customer.name}"? No se borra: deja de aparecer como activo y se puede reactivar.`,
      confirmLabel: 'Desactivar',
    });
    if (!ok) return;
  }
  const action = deactivate ? 'deactivate' : 'activate';
  const response = await apiFetch(`${API}/${customer.id}/${action}`, { method: 'POST' });
  if (!response.ok) {
    showAlert(await errorMessage(response), 'error');
    return;
  }
  showAlert(
    deactivate ? `Cliente "${customer.name}" desactivado` : `Cliente "${customer.name}" activado`,
    'success',
  );
  load();
}

// ─── Buscador y filtros ─────────────────────────────────────────────────────
// Espera 300 ms después de la última tecla antes de buscar
search.addEventListener(
  'input',
  debounce(() => {
    state.q = search.value.trim();
    state.page = 1;
    load();
  }, 300),
);

// Chips Todos / Activo / Inactivo (ui.js ya cambia cuál se ve azul)
document.getElementById('filtro-estado').addEventListener('click', (event) => {
  const chip = event.target.closest('.chip');
  if (!chip) return;
  state.status = chip.dataset.status;
  state.page = 1;
  load();
});

document.getElementById('btn-nuevo-cliente')?.addEventListener('click', openNew);

// Primera carga
if (user) load();
