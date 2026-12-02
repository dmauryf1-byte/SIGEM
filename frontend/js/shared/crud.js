// Pantalla de lista estándar (clientes, proveedores, productos, vendedores):
// listado paginado, buscador, filtros Todos/Activo/Inactivo, crear y editar en el mismo modal,
// ver detalle y desactivar/activar con confirmación. Cada pantalla solo dice QUÉ mostrar
// (columnas, detalle, permisos); este archivo resuelve el CÓMO.
//
// El HTML de la pantalla debe tener estos id: tabla (tbody), paginacion, buscar, filtro-estado,
// el modal del formulario (config.modal) con su form (config.form), su título (<modal>-title)
// y un aviso de error (form-alert), y el modal de detalle "modal-detalle" con "detalle".
// Todo dato del servidor se pinta con textContent (AGENTS.md §5.7).
import { apiFetch, errorMessage } from './api.js';
import { icon } from './icons.js';
import { debounce, iconButton, renderPager, renderRows, statusBadge } from './list.js';
import { startPage } from './page.js';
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
} from './ui.js';

const PAGE_SIZE = 20;

// Primera letra en mayúscula: "cliente" → "Cliente"
const capitalize = (text) => text.charAt(0).toUpperCase() + text.slice(1);

/**
 * config = {
 *   api: '/api/v1/customers',          ruta del recurso
 *   current, title,                    para el menú y la barra superior
 *   noun: { one: 'cliente', many: 'clientes', article: 'al' },  ("¿Desactivar al cliente…?")
 *   nameOf: (item) => item.name,       cómo se llama un registro en los mensajes
 *   columns: [(item) => contenido],    columnas propias (Estado y Acciones se agregan solas)
 *   details: (item) => [['Nombre', item.name], ...],
 *   modal: 'modal-cliente', form: 'form-cliente',
 *   canEdit: (user) => true,           quién crea y edita (solo la vista; el backend decide)
 *   canToggle: (user) => true,         quién desactiva y activa
 *
 *   Opcionales (para pantallas con algo extra, ej. Productos):
 *   toForm: (item) => valores,         cómo se llena el formulario al editar (por defecto: item)
 *   toPayload: (values, item) => body, qué se envía a la API (por defecto: los valores tal cual)
 *   onFormOpen: async (item) => {},    preparar el formulario antes de mostrarlo (item null = nuevo)
 *   extraActions: (item, reload, user) => [botones], acciones propias de cada fila
 *   onDetail: async (item) => node,    algo más para el detalle (ej. últimos movimientos)
 * }
 */
export async function startCrudScreen(config) {
  const { api, noun, nameOf } = config;
  const toForm = config.toForm ?? ((item) => item);
  const toPayload = config.toPayload ?? ((values) => values);
  const Noun = capitalize(noun.one);

  // ─── Marco de la página ───────────────────────────────────────────────────
  const user = await startPage({
    current: config.current,
    title: config.title,
    subtitle: `${capitalize(noun.many)} registrados`,
    actions: [],
  });
  if (!user) return; // sin sesión: auth.js ya mandó al login
  const canEdit = config.canEdit(user);
  const canToggle = config.canToggle(user);

  // Botón "Nuevo …" en la barra superior, solo si puede crear
  if (canEdit) addNewButton(`Nuevo ${noun.one}`, () => openForm(null));

  // ─── Elementos de la página ───────────────────────────────────────────────
  const tbody = document.getElementById('tabla');
  const pager = document.getElementById('paginacion');
  const search = document.getElementById('buscar');
  const form = document.getElementById(config.form);
  const formAlert = document.getElementById('form-alert');
  const formTitle = document.getElementById(`${config.modal}-title`);

  // Qué página, qué búsqueda y qué filtro se están viendo; y qué registro se edita
  const state = { page: 1, q: '', status: '' };
  let editing = null;

  // ─── Columnas: las propias + Estado + Acciones ────────────────────────────
  const columns = [...config.columns, (item) => statusBadge(item.is_active), rowActions];

  function rowActions(item) {
    const name = nameOf(item);
    const box = document.createElement('div');
    box.className = 'row-actions';
    box.append(iconButton({ icon: 'eye', label: `Ver ${name}`, onClick: () => showDetail(item) }));
    if (canEdit) {
      box.append(
        iconButton({ icon: 'edit', label: `Editar ${name}`, onClick: () => openForm(item) }),
      );
    }
    if (config.extraActions) box.append(...config.extraActions(item, load, user));
    if (canToggle) {
      box.append(
        item.is_active
          ? iconButton({
              icon: 'slash',
              label: `Desactivar ${name}`,
              tone: 'danger',
              onClick: () => toggleActive(item),
            })
          : iconButton({
              icon: 'checkCircle',
              label: `Activar ${name}`,
              tone: 'success',
              onClick: () => toggleActive(item),
            }),
      );
    }
    return box;
  }

  // ─── Cargar el listado ────────────────────────────────────────────────────
  let loadTicket = 0; // solo pinta la respuesta de la última carga pedida
  async function load() {
    const ticket = ++loadTicket;
    const params = new URLSearchParams({ page: state.page, size: PAGE_SIZE });
    if (state.q) params.set('q', state.q);
    if (state.status) params.set('status', state.status);

    const response = await apiFetch(`${api}?${params}`);
    if (!response.ok) {
      showAlert(await errorMessage(response), 'error');
      return;
    }
    const data = await response.json();
    if (ticket !== loadTicket) return; // llegó tarde: ya se pidió otra búsqueda o página

    // Si la página quedó vacía (ej. tras filtrar), volvemos a la última que tenga datos
    const lastPage = Math.max(1, Math.ceil(data.total / PAGE_SIZE));
    if (state.page > lastPage) {
      state.page = lastPage;
      return load();
    }

    const filtered = Boolean(state.q || state.status);
    const empty = filtered ? `No se encontraron ${noun.many}` : `Aún no hay ${noun.many}`;
    renderRows(tbody, data.items, columns, empty);
    renderPager(pager, data, (page) => {
      state.page = page;
      load();
    });
    updateSubtitle(filtered ? null : data.total);
  }

  // Subtítulo "N clientes registrados" (total sin filtros; con filtro se pide aparte)
  async function updateSubtitle(knownTotal) {
    let total = knownTotal;
    if (total === null) {
      const response = await apiFetch(`${api}?page=1&size=1`);
      if (!response.ok) return;
      ({ total } = await response.json());
    }
    const subtitle = document.querySelector('.topbar-subtitle');
    if (subtitle) {
      subtitle.textContent =
        total === 1 ? `1 ${noun.one} registrado` : `${total} ${noun.many} registrados`;
    }
  }

  // ─── Ver detalle ──────────────────────────────────────────────────────────
  let detailTicket = 0; // cuál detalle es el último que se abrió
  async function showDetail(item) {
    const ticket = ++detailTicket;
    const box = document.getElementById('detalle');
    renderDetails(box, [...config.details(item), ['Estado', statusBadge(item.is_active)]]);
    openModal('modal-detalle');
    if (!config.onDetail) return;
    const extra = await config.onDetail(item);
    // Si mientras llegaba la respuesta se abrió otro detalle, esta ya no le corresponde
    if (extra && ticket === detailTicket) box.append(extra);
  }

  // ─── Crear y editar (el mismo formulario) ────────────────────────────────
  // Mientras onFormOpen espera al servidor se ignoran otros clics: si no, una respuesta tardía
  // podría llenar el formulario con un registro y guardar sobre otro
  let opening = false;
  async function openForm(item) {
    if (opening) return;
    opening = true;
    try {
      await prepareForm(item);
    } finally {
      opening = false;
    }
  }

  async function prepareForm(item) {
    editing = item;
    formTitle.textContent = item ? `Editar ${noun.one}` : `Nuevo ${noun.one}`;
    clearForm(form);
    formAlert.hidden = true;
    if (config.onFormOpen) await config.onFormOpen(item);
    if (item) fillForm(form, toForm(item));
    openModal(config.modal);
  }

  // Primero valida el navegador (setupForm); luego decide el backend
  setupForm(form, async () => {
    formAlert.hidden = true;
    const response = await apiFetch(editing ? `${api}/${editing.id}` : api, {
      method: editing ? 'PUT' : 'POST',
      json: toPayload(readForm(form), editing),
    });

    if (!response.ok) {
      // Cada error debajo de su campo; los generales en el aviso del modal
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
    showAlert(`${Noun} "${nameOf(saved)}" ${editing ? 'actualizado' : 'registrado'}`, 'success');
    load();
  });

  // ─── Desactivar / activar ─────────────────────────────────────────────────
  async function toggleActive(item) {
    const deactivate = item.is_active;
    if (deactivate) {
      const ok = await confirmDialog({
        message: `¿Desactivar ${noun.article} ${noun.one} "${nameOf(item)}"? No se borra: deja de aparecer como activo y se puede reactivar.`,
        confirmLabel: 'Desactivar',
      });
      if (!ok) return;
    }
    const action = deactivate ? 'deactivate' : 'activate';
    const response = await apiFetch(`${api}/${item.id}/${action}`, { method: 'POST' });
    if (!response.ok) {
      showAlert(await errorMessage(response), 'error');
      return;
    }
    showAlert(`${Noun} "${nameOf(item)}" ${deactivate ? 'desactivado' : 'activado'}`, 'success');
    load();
  }

  // ─── Buscador y filtros ───────────────────────────────────────────────────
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

  // Lo que se escribió mientras se verificaba la sesión (antes de escuchar 'input') también cuenta
  state.q = search.value.trim();
  load();
  return { user, reload: load };
}

// Agrega el botón azul "+ Nuevo …" al lado de la campana de la barra superior
function addNewButton(label, onClick) {
  const actions = document.querySelector('.topbar-actions');
  if (!actions) return;
  const button = document.createElement('button');
  button.type = 'button';
  button.className = 'btn-primary';
  button.id = 'btn-nuevo';
  button.append(icon('plus', 16), label);
  button.addEventListener('click', onClick);
  actions.prepend(button);
}
