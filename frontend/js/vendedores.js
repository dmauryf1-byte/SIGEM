// Pantalla de vendedores (vendedores.html): listado, búsqueda, crear, ver, editar y desactivar.
// Habla con /api/v1/salespeople (SIGEM-007). Lo común de las pantallas de lista está en
// shared/crud.js; aquí solo va lo propio de vendedores.
import { startCrudScreen } from './shared/crud.js';
import { documentLabel, strongCell } from './shared/list.js';

const ADMIN_ROLE = 'Administrador';
const isAdmin = (user) => user.role === ADMIN_ROLE;

// La API devuelve la comisión como texto exacto ("5.50"); en pantalla va "5,5 %"
const percent = (rate) => `${Number(rate).toLocaleString('es-CO')} %`;

await startCrudScreen({
  api: '/api/v1/salespeople',
  current: 'vendedores',
  title: 'Vendedores',
  noun: { one: 'vendedor', many: 'vendedores', article: 'al' },
  nameOf: (v) => v.name,
  // Nombre · Documento · Correo · Teléfono · Comisión (+ Estado y Acciones), como el prototipo
  columns: [
    (v) => strongCell(v.name),
    (v) => documentLabel(v.document_type, v.document_number),
    (v) => v.email,
    (v) => v.phone,
    (v) => percent(v.commission_rate),
  ],
  details: (v) => [
    ['Nombre', v.name],
    ['Documento', `${v.document_type} ${v.document_number}`],
    ['Correo', v.email],
    ['Teléfono', v.phone],
    ['Comisión', percent(v.commission_rate)],
  ],
  modal: 'modal-vendedor',
  form: 'form-vendedor',
  // Solo el Administrador crea, edita y desactiva; el Vendedor solo consulta
  // (es solo la vista: el backend responde 403 igual, AGENTS.md §4)
  canEdit: isAdmin,
  canToggle: isAdmin,
  // Al editar, el campo numérico muestra "5.5" en vez de "5.50"
  toForm: (v) => ({ ...v, commission_rate: Number(v.commission_rate) }),
});
