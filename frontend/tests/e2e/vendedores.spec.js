import { expect, test } from '@playwright/test';

// Flujo real de vendedores contra la API (SIGEM-007). La BD de desarrollo guarda lo creado:
// cada corrida usa un documento y un nombre únicos.
const RUN = Date.now().toString().slice(-9);
const NAME = `Vendedora E2E ${RUN}`;

async function login(page, username) {
  await page.goto('/');
  await page.getByLabel('Usuario').fill(username);
  await page.getByLabel('Contraseña').fill(process.env.E2E_PASSWORD);
  await page.getByRole('button', { name: 'Iniciar sesión' }).click();
  await expect(page).toHaveURL(/dashboard\.html$/);
  await page.goto('/vendedores.html');
}

test.describe.configure({ mode: 'serial' }); // el segundo test usa el vendedor del primero

test('un Administrador crea, edita, ve, desactiva y reactiva un vendedor', async ({ page }) => {
  await login(page, 'e2e-admin');

  await page.getByRole('button', { name: 'Nuevo vendedor' }).click();
  const modal = page.getByRole('dialog', { name: 'Nuevo vendedor' });
  await modal.getByLabel(/^Nombre completo/).fill(NAME);
  await modal.getByLabel(/^Tipo de documento/).selectOption('Cédula de ciudadanía');
  await modal.getByLabel(/^Número de documento/).fill(`10${RUN}`);
  await modal.getByLabel(/^Correo/).fill('Ana.Gomez@Empresa.co');
  await modal.getByLabel(/^Teléfono/).fill('300 123 4567');
  await modal.getByLabel(/^Comisión/).fill('120');
  await modal.getByRole('button', { name: 'Guardar vendedor' }).click();
  await expect(modal.getByText('La comisión no puede ser mayor a 100')).toBeVisible();

  await modal.getByLabel(/^Comisión/).fill('5.5');
  await modal.getByRole('button', { name: 'Guardar vendedor' }).click();
  await expect(modal).toBeHidden();
  await expect(page.getByRole('status')).toContainText(`Vendedor "${NAME}" registrado`);

  const table = page.getByRole('table', { name: 'Vendedores' });
  await page.getByLabel('Buscar vendedores').fill(RUN);
  await expect(table.getByRole('row')).toHaveCount(2);
  await expect(table).toContainText('ana.gomez@empresa.co');
  await expect(table).toContainText('5,5 %');

  await page.getByRole('button', { name: `Editar ${NAME}` }).click();
  const edit = page.getByRole('dialog', { name: 'Editar vendedor' });
  await expect(edit.getByLabel(/^Comisión/)).toHaveValue('5.5');
  await edit.getByLabel(/^Comisión/).fill('7');
  await edit.getByRole('button', { name: 'Guardar vendedor' }).click();
  await expect(table).toContainText('7 %');

  await page.getByRole('button', { name: `Ver ${NAME}` }).click();
  const detail = page.getByRole('dialog', { name: 'Detalle del vendedor' });
  await expect(detail).toContainText('300 123 4567');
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

test('un Vendedor solo consulta vendedores', async ({ page }) => {
  await login(page, 'e2e');
  await page.getByLabel('Buscar vendedores').fill(RUN);
  await expect(page.getByRole('table', { name: 'Vendedores' })).toContainText(NAME);

  await expect(page.getByRole('button', { name: 'Nuevo vendedor' })).toHaveCount(0);
  await expect(page.getByRole('button', { name: `Editar ${NAME}` })).toHaveCount(0);
  await expect(page.getByRole('button', { name: `Desactivar ${NAME}` })).toHaveCount(0);
  await page.getByRole('button', { name: `Ver ${NAME}` }).click();
  await expect(page.getByRole('dialog', { name: 'Detalle del vendedor' })).toContainText('7 %');
});
