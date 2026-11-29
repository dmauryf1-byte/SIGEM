import { expect, test } from '@playwright/test';

// Flujo real de proveedores contra la API (SIGEM-008). La BD de desarrollo guarda lo creado:
// cada corrida usa un documento y una razón social únicos.
const RUN = Date.now().toString().slice(-9);
const NAME = `Distribuidora E2E ${RUN}`;

async function login(page, username) {
  await page.goto('/');
  await page.getByLabel('Usuario').fill(username);
  await page.getByLabel('Contraseña').fill(process.env.E2E_PASSWORD);
  await page.getByRole('button', { name: 'Iniciar sesión' }).click();
  await expect(page).toHaveURL(/dashboard\.html$/);
  await page.goto('/proveedores.html');
}

test.describe.configure({ mode: 'serial' }); // el segundo test usa el proveedor del primero

test('un Administrador crea, edita, ve, desactiva y reactiva un proveedor', async ({ page }) => {
  await login(page, 'e2e-admin');

  await page.getByRole('button', { name: 'Nuevo proveedor' }).click();
  const modal = page.getByRole('dialog', { name: 'Nuevo proveedor' });
  await modal.getByLabel(/^Razón social/).fill(NAME);
  await modal.getByLabel('Tipo de documento').selectOption('NIT');
  await modal.getByLabel('Número de documento').fill(`800${RUN}`);
  await modal.getByLabel(/^Nombre del contacto/).fill('Laura Méndez');
  await modal.getByLabel(/^Correo/).fill('no-es-correo');
  await modal.getByLabel('Teléfono').fill('601 345 6789');
  await modal.getByLabel('Ciudad').fill('Medellín');
  await modal.getByLabel('Dirección').fill('Carrera 50 # 30-15');
  await modal.getByRole('button', { name: 'Guardar proveedor' }).click();
  await expect(modal.getByText('El correo no es válido')).toBeVisible();

  await modal.getByLabel(/^Correo/).fill('Ventas@Andina.co');
  await modal.getByRole('button', { name: 'Guardar proveedor' }).click();
  await expect(modal).toBeHidden();
  await expect(page.getByRole('status')).toContainText(`Proveedor "${NAME}" registrado`);

  const table = page.getByRole('table', { name: 'Proveedores' });
  await page.getByLabel('Buscar proveedores').fill(RUN);
  await expect(table.getByRole('row')).toHaveCount(2);
  await expect(table).toContainText('ventas@andina.co');

  await page.getByRole('button', { name: `Editar ${NAME}` }).click();
  const edit = page.getByRole('dialog', { name: 'Editar proveedor' });
  await edit.getByLabel(/^Nombre del contacto/).fill('Pedro Ruiz');
  await edit.getByRole('button', { name: 'Guardar proveedor' }).click();
  await expect(table).toContainText('Pedro Ruiz');

  await page.getByRole('button', { name: `Ver ${NAME}` }).click();
  const detail = page.getByRole('dialog', { name: 'Detalle del proveedor' });
  await expect(detail).toContainText('Carrera 50 # 30-15');
  await detail.getByRole('button', { name: 'Cerrar' }).last().click();

  await page.getByRole('button', { name: `Desactivar ${NAME}` }).click();
  await page
    .getByRole('alertdialog', { name: 'Confirmación' })
    .getByRole('button', { name: 'Desactivar' })
    .click();
  await expect(table).toContainText('Inactivo');
  await page.getByRole('button', { name: `Activar ${NAME}` }).click();
  await expect(page.getByRole('status')).toContainText('activado');
});

test('un Vendedor solo consulta proveedores', async ({ page }) => {
  await login(page, 'e2e');
  await page.getByLabel('Buscar proveedores').fill(RUN);
  await expect(page.getByRole('table', { name: 'Proveedores' })).toContainText(NAME);

  await expect(page.getByRole('button', { name: 'Nuevo proveedor' })).toHaveCount(0);
  await expect(page.getByRole('button', { name: `Editar ${NAME}` })).toHaveCount(0);
  await expect(page.getByRole('button', { name: `Desactivar ${NAME}` })).toHaveCount(0);
  await page.getByRole('button', { name: `Ver ${NAME}` }).click();
  await expect(page.getByRole('dialog', { name: 'Detalle del proveedor' })).toContainText(
    'Pedro Ruiz',
  );
});
