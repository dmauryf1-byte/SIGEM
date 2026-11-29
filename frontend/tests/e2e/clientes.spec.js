import { expect, test } from '@playwright/test';

// Flujo real de clientes contra la API (SIGEM-005). La BD de desarrollo guarda lo que se crea,
// así que cada corrida usa un documento y un nombre únicos.
const RUN = Date.now().toString().slice(-9);
const NAME = `Ferretería E2E ${RUN}`;

async function login(page, username) {
  await page.goto('/');
  await page.getByLabel('Usuario').fill(username);
  await page.getByLabel('Contraseña').fill(process.env.E2E_PASSWORD);
  await page.getByRole('button', { name: 'Iniciar sesión' }).click();
  await expect(page).toHaveURL(/dashboard\.html$/);
  await page.goto('/clientes.html');
}

test.describe.configure({ mode: 'serial' }); // el segundo test usa el cliente del primero

test('un Vendedor crea, busca, edita y ve un cliente', async ({ page }) => {
  await login(page, 'e2e');

  // Crear: primero los obligatorios vacíos, luego datos válidos
  await page.getByRole('button', { name: 'Nuevo cliente' }).click();
  const modal = page.getByRole('dialog', { name: 'Nuevo cliente' });
  await modal.getByRole('button', { name: 'Guardar cliente' }).click();
  await expect(modal.getByText('El nombre es obligatorio')).toBeVisible();

  await modal.getByLabel(/^Nombre/).fill(NAME);
  await modal.getByLabel('Tipo de documento').selectOption('NIT');
  await modal.getByLabel('Número de documento').fill(`900.${RUN}`);
  await modal.getByLabel('Teléfono').fill('310 123 4567');
  await modal.getByLabel('Dirección').fill('Calle 10 # 20-30');
  await modal.getByRole('button', { name: 'Guardar cliente' }).click();
  await expect(modal).toBeHidden();
  await expect(page.getByRole('status')).toContainText(`Cliente "${NAME}" registrado`);

  // El mismo documento otra vez: el backend responde 409 y se ve debajo del campo
  await page.getByRole('button', { name: 'Nuevo cliente' }).click();
  await modal.getByLabel(/^Nombre/).fill('Repetido');
  await modal.getByLabel('Tipo de documento').selectOption('NIT');
  await modal.getByLabel('Número de documento').fill(`900${RUN}`);
  await modal.getByLabel('Teléfono').fill('3101234567');
  await modal.getByLabel('Dirección').fill('Calle 1');
  await modal.getByRole('button', { name: 'Guardar cliente' }).click();
  await expect(
    modal.getByText('Ya existe un cliente con ese tipo y número de documento'),
  ).toBeVisible();
  await modal.getByRole('button', { name: 'Cancelar' }).click();

  // Buscar por documento
  await page.getByLabel('Buscar clientes').fill(RUN);
  const table = page.getByRole('table', { name: 'Clientes' });
  await expect(table.getByRole('row')).toHaveCount(2); // encabezado + 1 cliente
  await expect(table).toContainText(`NIT 900${RUN}`);

  // Editar
  await page.getByRole('button', { name: `Editar ${NAME}` }).click();
  const editModal = page.getByRole('dialog', { name: 'Editar cliente' });
  await expect(editModal.getByLabel('Número de documento')).toHaveValue(`900${RUN}`);
  await editModal.getByLabel('Ciudad').fill('Medellín');
  await editModal.getByRole('button', { name: 'Guardar cliente' }).click();
  await expect(page.getByRole('status')).toContainText('actualizado');
  await expect(table).toContainText('Medellín');

  // Ver detalle
  await page.getByRole('button', { name: `Ver ${NAME}` }).click();
  const detail = page.getByRole('dialog', { name: 'Detalle del cliente' });
  await expect(detail).toContainText('Medellín');
  await expect(detail).toContainText('Activo');
  await detail.getByRole('button', { name: 'Cerrar' }).last().click();

  // Un Vendedor no ve el botón de desactivar
  await expect(page.getByRole('button', { name: `Desactivar ${NAME}` })).toHaveCount(0);
});

test('un Administrador desactiva y reactiva el cliente', async ({ page }) => {
  await login(page, 'e2e-admin');
  await page.getByLabel('Buscar clientes').fill(RUN);
  const table = page.getByRole('table', { name: 'Clientes' });
  await expect(table).toContainText(NAME);

  await page.getByRole('button', { name: `Desactivar ${NAME}` }).click();
  const confirm = page.getByRole('alertdialog', { name: 'Confirmación' });
  await expect(confirm).toContainText(NAME);
  await confirm.getByRole('button', { name: 'Desactivar' }).click();
  await expect(page.getByRole('status')).toContainText('desactivado');
  await expect(table).toContainText('Inactivo');

  // Con el filtro "Activo" ya no aparece
  await page.getByRole('button', { name: 'Activo', exact: true }).click();
  await expect(table).toContainText('No se encontraron clientes');
  await page.getByRole('button', { name: 'Todos' }).click();

  await page.getByRole('button', { name: `Activar ${NAME}` }).click();
  await expect(page.getByRole('status')).toContainText('activado');
  await expect(table).toContainText('Activo');
});

test('los tipos de documento con tilde se guardan (la página viaja en UTF-8)', async ({ page }) => {
  await login(page, 'e2e');
  await page.getByRole('button', { name: 'Nuevo cliente' }).click();
  const modal = page.getByRole('dialog', { name: 'Nuevo cliente' });
  await modal.getByLabel(/^Nombre/).fill(`Persona E2E ${RUN}`);
  await modal.getByLabel('Tipo de documento').selectOption('Cédula de ciudadanía');
  await modal.getByLabel('Número de documento').fill(`1${RUN}`);
  await modal.getByLabel('Teléfono').fill('3101234567');
  await modal.getByLabel('Dirección').fill('Calle 1');
  await modal.getByRole('button', { name: 'Guardar cliente' }).click();

  await expect(modal).toBeHidden();
  await page.getByLabel('Buscar clientes').fill(`1${RUN}`);
  await expect(page.getByRole('table', { name: 'Clientes' })).toContainText(`CC 1${RUN}`);
});
