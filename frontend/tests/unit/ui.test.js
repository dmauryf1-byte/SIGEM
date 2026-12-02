import { beforeEach, describe, expect, it } from 'vitest';
import {
  confirmDialog,
  fillForm,
  readForm,
  renderDetails,
  setupChips,
  setupModals,
  setupPendingForm,
  setupTabs,
  showServerErrors,
  validateForm,
} from '../../js/shared/ui.js';

// Arma el DOM con createElement (las reglas del proyecto no permiten innerHTML)
function input(id, attrs = {}) {
  const node = document.createElement('input');
  node.id = id;
  for (const [key, value] of Object.entries(attrs)) {
    if (key === 'required') node.required = value;
    else node.setAttribute(key, value);
  }
  const error = document.createElement('div');
  error.id = `${id}-error`;
  error.hidden = true;
  return [node, error];
}

let form;
beforeEach(() => {
  document.body.replaceChildren();
  form = document.createElement('form');
  document.body.append(form);
});

describe('validateForm', () => {
  it('marca los obligatorios vacíos con su mensaje y enfoca el primero', () => {
    const [nombre, nombreError] = input('nombre', { required: true, 'data-error': 'Falta' });
    const [ciudad] = input('ciudad');
    form.append(nombre, nombreError, ciudad);

    expect(validateForm(form)).toBe(false);
    expect(nombreError.textContent).toBe('Falta');
    expect(nombreError.hidden).toBe(false);
    expect(nombre.getAttribute('aria-invalid')).toBe('true');
    expect(document.activeElement).toBe(nombre);
    expect(ciudad.getAttribute('aria-invalid')).toBe('false');
  });

  it('rechaza correos mal escritos y números bajo el mínimo', () => {
    const [email, emailError] = input('email', { type: 'email' });
    const [stock, stockError] = input('stock', {
      type: 'number',
      min: '0',
      'data-min-error': 'El stock no puede ser negativo',
    });
    email.value = 'no-es-correo';
    stock.value = '-1';
    form.append(email, emailError, stock, stockError);

    expect(validateForm(form)).toBe(false);
    expect(emailError.textContent).toBe('El correo no es válido');
    expect(stockError.textContent).toBe('El stock no puede ser negativo');
  });

  it('rechaza números sobre el máximo y acepta el límite', () => {
    const [rate, rateError] = input('rate', {
      type: 'number',
      max: '100',
      'data-max-error': 'La comisión no puede ser mayor a 100',
    });
    form.append(rate, rateError);

    rate.value = '100.5';
    expect(validateForm(form)).toBe(false);
    expect(rateError.textContent).toBe('La comisión no puede ser mayor a 100');
    rate.value = '100';
    expect(validateForm(form)).toBe(true);
  });

  it('acepta el formulario correcto y borra errores anteriores', () => {
    const [nombre, nombreError] = input('nombre', { required: true });
    form.append(nombre, nombreError);
    validateForm(form);

    nombre.value = 'Ferretería';
    expect(validateForm(form)).toBe(true);
    expect(nombreError.hidden).toBe(true);
    expect(nombre.classList.contains('error')).toBe(false);
  });
});

describe('modales y formularios pendientes', () => {
  function buildModal() {
    const opener = document.createElement('button');
    opener.dataset.open = 'modal-x';
    const overlay = document.createElement('div');
    overlay.className = 'modal-overlay';
    overlay.id = 'modal-x';
    overlay.hidden = true;
    const [nombre, nombreError] = input('nombre', { required: true });
    form.id = 'form-x';
    form.append(nombre, nombreError);
    overlay.append(form);
    const alertBox = document.createElement('div');
    alertBox.id = 'page-alert';
    alertBox.hidden = true;
    document.body.append(opener, overlay, alertBox);
    return { opener, overlay, nombre, alertBox };
  }

  it('data-open abre el modal y Escape lo cierra', () => {
    const { opener, overlay, nombre } = buildModal();
    setupModals(document.body);

    opener.click();
    expect(overlay.hidden).toBe(false);
    expect(document.activeElement).toBe(nombre);

    document.body.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true }));
    expect(overlay.hidden).toBe(true);
  });

  it('con datos válidos cierra el modal y muestra el aviso', () => {
    const { overlay, nombre, alertBox } = buildModal();
    overlay.hidden = false;
    setupPendingForm('form-x', 'Se conecta en SIGEM-005');

    nombre.value = 'Ana';
    form.dispatchEvent(new Event('submit', { cancelable: true }));

    expect(overlay.hidden).toBe(true);
    expect(alertBox.hidden).toBe(false);
    expect(alertBox.textContent).toBe('Se conecta en SIGEM-005');
    expect(nombre.value).toBe('');
  });

  it('con datos inválidos no cierra el modal', () => {
    const { overlay, alertBox } = buildModal();
    overlay.hidden = false;
    setupPendingForm('form-x', 'x');

    form.dispatchEvent(new Event('submit', { cancelable: true }));

    expect(overlay.hidden).toBe(false);
    expect(alertBox.hidden).toBe(true);
  });
});

describe('chips y pestañas', () => {
  it('solo un chip del grupo queda activo', () => {
    const group = document.createElement('div');
    group.className = 'chips';
    const chips = ['Todos', 'Activo'].map((label, i) => {
      const chip = document.createElement('button');
      chip.className = i === 0 ? 'chip active' : 'chip';
      chip.textContent = label;
      return chip;
    });
    group.append(...chips);
    document.body.append(group);
    setupChips(document.body);

    chips[1].click();

    expect(chips[0].classList.contains('active')).toBe(false);
    expect(chips[1].classList.contains('active')).toBe(true);
    expect(chips[1].getAttribute('aria-pressed')).toBe('true');
  });

  it('la pestaña elegida muestra su panel y oculta los demás', () => {
    const tablist = document.createElement('div');
    const panels = ['a', 'b'].map((id) => {
      const tab = document.createElement('button');
      tab.setAttribute('role', 'tab');
      tab.setAttribute('aria-controls', id);
      tablist.append(tab);
      const panel = document.createElement('div');
      panel.id = id;
      document.body.append(panel);
      return panel;
    });
    document.body.append(tablist);
    setupTabs(tablist);

    tablist.querySelectorAll('[role="tab"]')[1].click();

    expect(panels[0].hidden).toBe(true);
    expect(panels[1].hidden).toBe(false);
  });
});

describe('leer, llenar y errores del backend', () => {
  function field(name, id, tag = 'input') {
    const node = document.createElement(tag);
    node.name = name;
    node.id = id;
    const error = document.createElement('div');
    error.id = `${id}-error`;
    error.hidden = true;
    form.append(node, error);
    return [node, error];
  }

  it('readForm devuelve los valores por name y fillForm los pone (null como vacío)', () => {
    const [nombre] = field('name', 'nombre');
    const [ciudad] = field('city', 'ciudad');

    fillForm(form, { name: 'Ana', city: null, ignored: 'x' });
    expect(nombre.value).toBe('Ana');
    expect(ciudad.value).toBe('');

    nombre.value = 'Beatriz';
    expect(readForm(form)).toEqual({ name: 'Beatriz', city: '' });
  });

  it('showServerErrors pinta cada error bajo su campo y devuelve los que no tienen campo', () => {
    const [documento, documentoError] = field('document_number', 'documento_id');

    const leftover = showServerErrors(form, [
      { field: 'document_number', code: 'taken', message: 'Ya existe' },
      { field: null, code: 'x', message: 'Error general' },
      { field: 'no_existe', code: 'y', message: 'Otro' },
    ]);

    expect(documentoError.textContent).toBe('Ya existe');
    expect(documentoError.hidden).toBe(false);
    expect(documento.getAttribute('aria-invalid')).toBe('true');
    expect(document.activeElement).toBe(documento);
    expect(leftover).toEqual(['Error general', 'Otro']);
  });
});

describe('confirmDialog', () => {
  it('Confirmar resuelve true, quita el modal y devuelve el foco', async () => {
    const trigger = document.createElement('button');
    document.body.append(trigger);
    trigger.focus();

    const answer = confirmDialog({ message: '¿Desactivar a Ana?', confirmLabel: 'Desactivar' });
    const dialog = document.querySelector('[role="alertdialog"]');
    expect(dialog.textContent).toContain('¿Desactivar a Ana?');
    expect(document.activeElement.textContent).toBe('Desactivar');

    document.activeElement.click();
    await expect(answer).resolves.toBe(true);
    expect(document.querySelector('[role="alertdialog"]')).toBeNull();
    expect(document.activeElement).toBe(trigger);
  });

  it('Cancelar o Escape resuelven false; danger usa el botón rojo', async () => {
    const first = confirmDialog({ message: 'a', danger: true });
    expect(document.querySelector('.btn-danger')).not.toBeNull();
    [...document.querySelectorAll('button')].find((b) => b.textContent === 'Cancelar').click();
    await expect(first).resolves.toBe(false);

    const second = confirmDialog({ message: 'b' });
    document.activeElement.dispatchEvent(
      new KeyboardEvent('keydown', { key: 'Escape', bubbles: true }),
    );
    await expect(second).resolves.toBe(false);
  });

  it('el mensaje se pinta como texto', async () => {
    const answer = confirmDialog({ message: '<b>x</b>' });
    expect(document.querySelector('[role="alertdialog"] b')).toBeNull();
    document.activeElement.click();
    await answer;
  });
});

describe('renderDetails', () => {
  it('pinta pares etiqueta/valor; los vacíos se muestran con guion', () => {
    const box = document.createElement('div');
    const badge = document.createElement('span');

    renderDetails(box, [
      ['Nombre', 'Ana'],
      ['Ciudad', null],
      ['Estado', badge],
    ]);

    const labels = [...box.querySelectorAll('dt')].map((dt) => dt.textContent);
    const values = [...box.querySelectorAll('dd')];
    expect(labels).toEqual(['Nombre', 'Ciudad', 'Estado']);
    expect(values[1].textContent).toBe('—');
    expect(values[2].firstChild).toBe(badge);
  });
});
