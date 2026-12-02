import { expect, test } from '@playwright/test';

// Flujo real de productos e inventario contra la API (SIGEM-006). La BD de desarrollo guarda
// lo creado: cada corrida usa nombres y un documento únicos.
const RUN = Date.now().toString().slice(-9);
const SUPPLIER = `Proveedor Prod E2E ${RUN}`;
const NAME = `Resma E2E ${RUN}`;

async function login(page, username) {
  await page.goto('/');
  await page.getByLabel('Usuario').fill(username);
  await page.getByLabel('Contraseña').fill(process.env.E2E_PASSWORD);
  await page.getByRole('button', { name: 'Iniciar sesión' }).click();
  await expect(page).toHaveURL(/dashboard\.html$/);
}

test.describe.configure({ mode: 'serial' }); // el segundo test usa el producto del primero

test('un Administrador crea, edita, ajusta el stock y ve el movimiento', async ({ page }) => {
  await login(page, 'e2e-admin');
  // Todo producto exige un proveedor activo: se crea por la API con la sesión del navegador
  const supplier = await page.request.post('/api/v1/suppliers', {
    data: {
      business_name: SUPPLIER,
      document_type: 'NIT',
      document_number: `900${RUN}`,
      contact_name: 'Laura Méndez',
      email: 'ventas@papeleria.co',
      phone: '601 345 6789',
      address: 'Carrera 50 # 30-15',
      city: 'Medellín',
    },
  });
  expect(supplier.status()).toBe(201);
  await page.goto('/productos.html');

  await page.getByRole('button', { name: 'Nuevo producto' }).click();
  const modal = page.getByRole('dialog', { name: 'Nuevo producto' });
  await modal.getByLabel(/^Nombre del producto/).fill(NAME);
  await modal.getByLabel(/^Proveedor/).selectOption({ label: SUPPLIER });
  await modal.getByLabel(/^Precio de compra/).fill('20000');
  await modal.getByLabel(/^Precio de venta/).fill('28500');
  await modal.getByLabel(/^IVA/).selectOption('19');
  await modal.getByLabel(/^Stock inicial/).fill('-3');
  await modal.getByRole('button', { name: 'Guardar producto' }).click();
  await expect(modal.getByText('El stock no puede ser negativo')).toBeVisible();

  await modal.getByLabel(/^Stock inicial/).fill('3');
  await modal.getByRole('button', { name: 'Guardar producto' }).click();
  await expect(modal).toBeHidden();
  await expect(page.getByRole('status')).toContainText(`Producto "${NAME}" registrado`);

  const table = page.getByRole('table', { name: 'Productos' });
  await page.getByLabel('Buscar productos').fill(RUN);
  await expect(table.getByRole('row')).toHaveCount(2);
  await expect(table).toContainText('$28.500');
  await expect(table).toContainText('bajo'); // 3 unidades: stock bajo

  // Editar no muestra el stock: solo cambia con "Ajustar stock"
  await page.getByRole('button', { name: `Editar ${NAME}` }).click();
  const edit = page.getByRole('dialog', { name: 'Editar producto' });
  await expect(edit.getByLabel(/^Stock inicial/)).toBeHidden();
  await edit.getByLabel(/^Precio de venta/).fill('30000');
  await edit.getByRole('button', { name: 'Guardar producto' }).click();
  await expect(table).toContainText('$30.000');

  // Restar más de lo que hay responde 409 y no cambia nada
  await page.getByRole('button', { name: `Ajustar stock de ${NAME}` }).click();
  const adjust = page.getByRole('dialog', { name: 'Ajustar stock' });
  await adjust.getByLabel(/^Cantidad/).fill('-5');
  await adjust.getByLabel(/^Motivo/).fill('Prueba de faltante');
  await adjust.getByRole('button', { name: 'Guardar ajuste' }).click();
  await expect(adjust).toContainText('No hay stock suficiente: hay 3 unidades');

  await adjust.getByLabel(/^Cantidad/).fill('10');
  await adjust.getByLabel(/^Motivo/).fill('Compra de reposición');
  await adjust.getByRole('button', { name: 'Guardar ajuste' }).click();
  await expect(adjust).toBeHidden();
  await expect(page.getByRole('status')).toContainText('ahora hay 13 unidades');
  await expect(table).not.toContainText('bajo');

  await page.getByRole('button', { name: `Ver ${NAME}` }).click();
  const detail = page.getByRole('dialog', { name: 'Detalle del producto' });
  await expect(detail).toContainText('+10');
  await expect(detail).toContainText('Compra de reposición · queda 13');
  await expect(detail).toContainText('Stock inicial · queda 3');
  await detail.getByRole('button', { name: 'Cerrar' }).last().click();
});

test('un Vendedor solo consulta productos', async ({ page }) => {
  await login(page, 'e2e');
  await page.goto('/productos.html');
  await page.getByLabel('Buscar productos').fill(RUN);
  await expect(page.getByRole('table', { name: 'Productos' })).toContainText(NAME);

  await expect(page.getByRole('button', { name: 'Nuevo producto' })).toHaveCount(0);
  await expect(page.getByRole('button', { name: `Editar ${NAME}` })).toHaveCount(0);
  await expect(page.getByRole('button', { name: `Ajustar stock de ${NAME}` })).toHaveCount(0);
  await expect(page.getByRole('button', { name: `Desactivar ${NAME}` })).toHaveCount(0);
  await page.getByRole('button', { name: `Ver ${NAME}` }).click();
  await expect(page.getByRole('dialog', { name: 'Detalle del producto' })).toContainText(
    'Compra de reposición',
  );
});

// Respuestas lentas: la primera petición que coincide tarda; las demás pasan de inmediato
async function delayFirst(page, pattern) {
  let first = true;
  await page.route(pattern, async (route) => {
    if (first) {
      first = false;
      await new Promise((resolve) => setTimeout(resolve, 1500));
    }
    await route.continue();
  });
}

test('una respuesta lenta no mezcla dos productos al editar ni en el detalle', async ({ page }) => {
  const OTHER = `Carpeta E2E ${RUN}`;
  await login(page, 'e2e-admin');
  const suppliers = await page.request.get(`/api/v1/suppliers?q=${RUN}`);
  const [{ id: supplierId }] = (await suppliers.json()).items;
  const created = await page.request.post('/api/v1/products', {
    data: {
      name: OTHER,
      supplier_id: supplierId,
      purchase_price: '1000',
      sale_price: '1500',
      vat_rate: 0,
      stock: 0,
    },
  });
  expect(created.status()).toBe(201);
  await page.goto('/productos.html');
  await expect(page.getByText(/^Mostrando/)).toBeVisible(); // la lista cargó: el buscador ya escucha
  await page.getByLabel('Buscar productos').fill(RUN);
  const table = page.getByRole('table', { name: 'Productos' });
  await expect(table.getByRole('row')).toHaveCount(3);

  // Editar: el primer clic espera la lista de proveedores; el segundo no debe colarse
  await delayFirst(page, '**/api/v1/suppliers?*');
  await page.getByRole('button', { name: `Editar ${NAME}` }).click();
  await page.getByRole('button', { name: `Editar ${OTHER}` }).click();
  const edit = page.getByRole('dialog', { name: 'Editar producto' });
  await expect(edit.getByLabel(/^Nombre del producto/)).toHaveValue(NAME);
  await page.waitForTimeout(2000); // deja llegar la respuesta lenta
  await expect(edit.getByLabel(/^Nombre del producto/)).toHaveValue(NAME);
  await edit.getByLabel(/^Precio de venta/).fill('31000');
  await edit.getByRole('button', { name: 'Guardar producto' }).click();
  await expect(table).toContainText('$31.000');
  await expect(table).toContainText(OTHER);
  await expect(table).toContainText('$1.500');

  // Detalle: los movimientos de un producto no aparecen en el detalle de otro
  await delayFirst(page, '**/stock-movements?*');
  await page.getByRole('button', { name: `Ver ${NAME}` }).click();
  const detail = page.getByRole('dialog', { name: 'Detalle del producto' });
  await detail.getByRole('button', { name: 'Cerrar' }).last().click();
  await page.getByRole('button', { name: `Ver ${OTHER}` }).click();
  await expect(detail).toContainText('Sin movimientos todavía');
  await page.waitForTimeout(2000);
  await expect(detail).not.toContainText('Compra de reposición');
});
