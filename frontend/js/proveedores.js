// Pantalla de proveedores (proveedores.html): listado, búsqueda, crear, ver, editar y desactivar.
// Habla con /api/v1/suppliers (SIGEM-008). Lo común de las pantallas de lista está en
// shared/crud.js; aquí solo va lo propio de proveedores.
import { startCrudScreen } from './shared/crud.js';
import { documentLabel, strongCell } from './shared/list.js';

const ADMIN_ROLE = 'Administrador';
const isAdmin = (user) => user.role === ADMIN_ROLE;

await startCrudScreen({
  api: '/api/v1/suppliers',
  current: 'proveedores',
  title: 'Proveedores',
  noun: { one: 'proveedor', many: 'proveedores', article: 'al' },
  nameOf: (s) => s.business_name,
  // Razón social · Documento · Contacto · Correo · Teléfono · Ciudad (+ Estado y Acciones)
  columns: [
    (s) => strongCell(s.business_name),
    (s) => documentLabel(s.document_type, s.document_number),
    (s) => s.contact_name,
    (s) => s.email,
    (s) => s.phone,
    (s) => s.city,
  ],
  details: (s) => [
    ['Razón social', s.business_name],
    ['Documento', `${s.document_type} ${s.document_number}`],
    ['Contacto', s.contact_name],
    ['Correo', s.email],
    ['Teléfono', s.phone],
    ['Dirección', s.address],
    ['Ciudad', s.city],
  ],
  modal: 'modal-proveedor',
  form: 'form-proveedor',
  // Solo el Administrador crea, edita y desactiva; el Vendedor solo consulta
  // (es solo la vista: el backend responde 403 igual, AGENTS.md §4)
  canEdit: isAdmin,
  canToggle: isAdmin,
});
