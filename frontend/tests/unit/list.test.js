import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import {
  debounce,
  documentLabel,
  iconButton,
  money,
  renderPager,
  renderRows,
  statusBadge,
  strongCell,
} from '../../js/shared/list.js';

beforeEach(() => document.body.replaceChildren());

describe('statusBadge', () => {
  it('Activo en verde e Inactivo en gris (DESIGN.md §1)', () => {
    expect(statusBadge(true).className).toBe('badge badge-green');
    expect(statusBadge(true).textContent).toBe('Activo');
    expect(statusBadge(false).className).toBe('badge badge-gray');
    expect(statusBadge(false).textContent).toBe('Inactivo');
  });
});

describe('iconButton', () => {
  it('tiene nombre accesible, ícono y llama a onClick', () => {
    const onClick = vi.fn();
    const button = iconButton({ icon: 'eye', label: 'Ver', onClick, tone: 'danger' });

    expect(button.getAttribute('aria-label')).toBe('Ver');
    expect(button.title).toBe('Ver');
    expect(button.className).toBe('btn-icon danger');
    expect(button.querySelector('svg')).not.toBeNull();
    button.click();
    expect(onClick).toHaveBeenCalledOnce();
  });
});

describe('renderRows', () => {
  it('pinta cada celda como texto, nunca como HTML (AGENTS.md §5.7)', () => {
    const tbody = document.createElement('tbody');
    const items = [{ name: '<img src=x onerror=alert(1)>', city: null }];

    renderRows(tbody, items, [(item) => item.name, (item) => item.city ?? '—'], 'Vacío');

    const cells = tbody.querySelectorAll('td');
    expect(cells[0].textContent).toBe('<img src=x onerror=alert(1)>');
    expect(tbody.querySelector('img')).toBeNull();
    expect(cells[1].textContent).toBe('—');
  });

  it('acepta nodos y listas de nodos en una celda', () => {
    const tbody = document.createElement('tbody');
    const a = document.createElement('button');
    const b = document.createElement('button');

    renderRows(tbody, [{}], [() => [a, b]], 'Vacío');

    expect(tbody.querySelector('td').children).toHaveLength(2);
  });

  it('sin filas muestra el mensaje vacío ocupando todas las columnas', () => {
    const tbody = document.createElement('tbody');

    renderRows(tbody, [], [() => 'a', () => 'b', () => 'c'], 'No se encontraron clientes');

    const row = tbody.querySelector('tr');
    expect(row.className).toBe('empty-row');
    expect(row.firstChild.colSpan).toBe(3);
    expect(row.textContent).toBe('No se encontraron clientes');
  });
});

describe('renderPager', () => {
  it('muestra el rango y deshabilita Anterior en la primera página', () => {
    const footer = document.createElement('div');
    const onPage = vi.fn();

    renderPager(footer, { page: 1, size: 20, total: 45 }, onPage);

    expect(footer.textContent).toContain('Mostrando 1–20 de 45');
    const [prev, next] = footer.querySelectorAll('button');
    expect(prev.disabled).toBe(true);
    next.click();
    expect(onPage).toHaveBeenCalledWith(2);
  });

  it('en la última página deshabilita Siguiente', () => {
    const footer = document.createElement('div');
    const onPage = vi.fn();

    renderPager(footer, { page: 3, size: 20, total: 45 }, onPage);

    expect(footer.textContent).toContain('Mostrando 41–45 de 45');
    const [prev, next] = footer.querySelectorAll('button');
    expect(next.disabled).toBe(true);
    prev.click();
    expect(onPage).toHaveBeenCalledWith(2);
  });

  it('sin resultados se oculta', () => {
    const footer = document.createElement('div');

    renderPager(footer, { page: 1, size: 20, total: 0 }, vi.fn());

    expect(footer.hidden).toBe(true);
  });
});

describe('debounce', () => {
  beforeEach(() => vi.useFakeTimers());
  afterEach(() => vi.useRealTimers());

  it('solo llama una vez con el último valor cuando dejan de escribir', () => {
    const fn = vi.fn();
    const debounced = debounce(fn, 300);

    debounced('f');
    debounced('fe');
    vi.advanceTimersByTime(299);
    expect(fn).not.toHaveBeenCalled();
    debounced('fer');
    vi.advanceTimersByTime(300);

    expect(fn).toHaveBeenCalledOnce();
    expect(fn).toHaveBeenCalledWith('fer');
  });
});

describe('celdas comunes', () => {
  it('documento abreviado y nombre en negrita', () => {
    expect(documentLabel('Cédula de ciudadanía', '1020')).toBe('CC 1020');
    expect(documentLabel('NIT', '900-1')).toBe('NIT 900-1');
    expect(documentLabel('Otro', '1')).toBe('Otro 1');
    expect(strongCell('<b>Ana</b>').textContent).toBe('<b>Ana</b>');
    expect(strongCell('Ana').className).toBe('cell-strong');
  });
});

describe('money', () => {
  it('formatea pesos con separador de miles y sin decimales', () => {
    expect(money('28500.00')).toBe('$28.500');
    expect(money('2345000')).toBe('$2.345.000');
    expect(money('0.00')).toBe('$0');
  });
});
