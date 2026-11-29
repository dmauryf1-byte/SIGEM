// Pantalla de clientes (clientes.html): listado, búsqueda, crear, ver, editar y desactivar.
// Habla con /api/v1/customers (SIGEM-005). El funcionamiento común de las pantallas de lista
// está en shared/crud.js; aquí solo va lo propio de clientes.
import { startCrudScreen } from './shared/crud.js';
import { documentLabel, strongCell } from './shared/list.js';

const ADMIN_ROLE = 'Administrador';

await startCrudScreen({
  api: '/api/v1/customers',
  current: 'clientes',
  title: 'Clientes',
  noun: { one: 'cliente', many: 'clientes', article: 'al' },
  nameOf: (c) => c.name,
  // Columnas: Nombre · Documento · Teléfono · Dirección · Ciudad (Estado y Acciones las pone crud.js)
  columns: [
    (c) => strongCell(c.name),
    (c) => documentLabel(c.document_type, c.document_number),
    (c) => c.phone,
    (c) => c.address,
    (c) => c.city ?? '—',
  ],
  details: (c) => [
    ['Nombre', c.name],
    ['Documento', `${c.document_type} ${c.document_number}`],
    ['Razón social', c.business_name],
    ['Teléfono', c.phone],
    ['Dirección', c.address],
    ['Ciudad', c.city],
  ],
  modal: 'modal-cliente',
  form: 'form-cliente',
  // Los dos roles crean y editan; desactivar es del Administrador (el backend también lo valida)
  canEdit: () => true,
  canToggle: (user) => user.role === ADMIN_ROLE,
});
