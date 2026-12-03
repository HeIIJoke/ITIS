import { authenticatedFetch, readError } from '../auth.js';

export function filterDisciplines(items, query = '') {
  const term = query.trim().toLocaleLowerCase('ru');
  return items.filter((item) => String(item.name ?? '').toLocaleLowerCase('ru').includes(term));
}

export function filterTeachers(items, query = '') {
  return filterDisciplines(items, query);
}

function element(tag, value, className) {
  const node = document.createElement(tag);
  if (value !== undefined) node.textContent = value;
  if (className) node.className = className;
  return node;
}

function card(item) {
  const details = element('details', undefined, 'discipline-card');
  const summary = element('summary');
  const heading = element('div');
  heading.append(element('strong', item.name, 'discipline-name'));
  heading.append(element('span', `${item.major_name || 'Направление не указано'} · Семестр ${item.semester}`, 'discipline-meta'));
  summary.append(heading);
  const body = element('div', undefined, 'discipline-detail');
  const values = [
    ['Направление', item.major_name], ['Семестр', item.semester],
    ['Форма контроля', item.control_type], ['Часы', item.total_hours],
    ['Описание', item.description],
  ];
  for (const [label, value] of values) {
    body.append(element('p', `${label}: ${value ?? 'Не указано'}`));
  }
  const teachers = element('p', 'Преподаватели: ');
  if (!item.teachers?.length) teachers.append('Не указаны');
  else item.teachers.forEach((teacher, index) => {
    if (index) teachers.append(', ');
    const link = element('a', teacher.name);
    link.href = `/teachers/${Number(teacher.id)}`;
    link.setAttribute('data-link', '');
    teachers.append(link);
  });
  body.append(teachers);
  details.append(summary, body);
  return details;
}

async function request(url, options) {
  const response = await authenticatedFetch(url, options);
  if (!response.ok) throw new Error(await readError(response, 'Не удалось выполнить запрос.'));
  return response.json();
}

export async function initDisciplinesPage(canAdd = false) {
  const root = document.querySelector('.disciplines-page');
  if (!root) return;
  const search = root.querySelector('#discipline-search');
  const list = root.querySelector('#discipline-list');
  const status = root.querySelector('#disciplines-status');
  const admin = root.querySelector('#discipline-admin');
  const form = root.querySelector('#discipline-form');
  const formStatus = root.querySelector('#discipline-form-status');
  const submit = form.querySelector('button[type="submit"]');
  let items = [];
  let loaded = false;

  function render() {
    if (!loaded) return;
    const visible = filterDisciplines(items, search.value);
    list.replaceChildren(...visible.map(card));
    status.textContent = visible.length ? '' : 'Дисциплины не найдены.';
  }
  search.addEventListener('input', render);
  async function load() {
    loaded = false;
    status.textContent = 'Загрузка дисциплин...';
    try {
      items = await request('/api/disciplines');
      loaded = true;
      render();
      return true;
    } catch (error) {
      list.replaceChildren();
      status.textContent = error.message;
      return false;
    }
  }

  await load();
  if (!canAdd || !root.isConnected) return;
  admin.hidden = false;
  let picker;
  try {
    const options = await request('/api/disciplines/options');
    const majorSelect = form.elements.namedItem('major_id');
    majorSelect.append(new Option('Не указано', ''));
    options.majors.forEach((m) => majorSelect.append(new Option(m.name, m.id)));
    picker = initTeacherPicker(form, options.teachers);
    submit.disabled = false;
  } catch (error) {
    formStatus.textContent = error.message;
    return;
  }
  form.addEventListener('submit', async (event) => {
    event.preventDefault();
    const data = new FormData(form);
    const optional = (name) => String(data.get(name) || '').trim() || null;
    const body = {
      name: data.get('name'),
      major_id: optional('major_id') === null ? null : Number(data.get('major_id')),
      semester: Number(data.get('semester')),
      total_hours: optional('total_hours') === null ? null : Number(data.get('total_hours')),
      control_type: optional('control_type'), description: optional('description'),
      teacher_ids: picker.values(),
    };
    submit.disabled = true;
    try {
      await request('/api/disciplines', {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body),
      });
      form.reset();
      search.value = '';
      picker.reset();
      formStatus.textContent = 'Дисциплина добавлена.';
      if (!await load()) formStatus.textContent = 'Дисциплина добавлена, но список не обновился. Перезагрузите страницу.';
    } catch (error) {
      formStatus.textContent = error.message;
    } finally {
      submit.disabled = false;
    }
  });
}

function initTeacherPicker(form, teachers) {
  const toggle = form.querySelector('#teacher-toggle');
  const toggleText = form.querySelector('#teacher-toggle-text');
  const panel = form.querySelector('#teacher-panel');
  const search = form.querySelector('#teacher-search');
  const options = form.querySelector('#teacher-options');
  const status = form.querySelector('#teacher-status');
  const selected = form.querySelector('#teacher-selected');
  const done = form.querySelector('#teacher-done');
  const ids = new Set();
  const MAX_TEACHERS = 100;

  function sync() {
    toggleText.textContent = ids.size ? `Выбрано преподавателей: ${ids.size}` : 'Выберите преподавателей';
    selected.replaceChildren();
    teachers.filter((t) => ids.has(Number(t.id))).forEach((t) => {
      const chip = element('button', `${t.name} ×`, 'teacher-chip');
      chip.type = 'button';
      chip.setAttribute('aria-label', `Убрать: ${t.name}`);
      chip.addEventListener('click', () => {
        ids.delete(Number(t.id));
        renderOptions();
        toggle.focus();
      });
      selected.append(chip);
    });
    options.querySelectorAll('input[type="checkbox"]').forEach((box) => {
      box.checked = ids.has(Number(box.value));
      box.disabled = !box.checked && ids.size >= MAX_TEACHERS;
    });
    status.textContent = !teachers.length ? 'В базе пока нет преподавателей.' :
      !options.children.length ? 'Преподаватели не найдены.' :
      ids.size >= MAX_TEACHERS ? 'Достигнут предел: 100 преподавателей.' : '';
  }

  function renderOptions() {
    options.replaceChildren();
    filterTeachers(teachers, search.value).forEach((t) => {
      const label = element('label', undefined, 'teacher-option');
      const box = document.createElement('input');
      box.type = 'checkbox';
      box.value = String(t.id);
      box.addEventListener('change', () => {
        if (box.checked && ids.size < MAX_TEACHERS) ids.add(Number(t.id));
        else if (!box.checked) ids.delete(Number(t.id));
        sync();
      });
      label.append(box, element('span', t.name));
      options.append(label);
    });
    sync();
  }

  function setOpen(open, focus = true) {
    panel.hidden = !open;
    toggle.setAttribute('aria-expanded', String(open));
    if (focus) (open ? search : toggle).focus();
  }
  toggle.addEventListener('click', () => setOpen(panel.hidden));
  done.addEventListener('click', () => setOpen(false));
  search.addEventListener('input', renderOptions);
  panel.addEventListener('keydown', (event) => {
    if (event.key === 'Escape') { event.preventDefault(); setOpen(false); }
    if (event.key === 'Enter' && event.target === search) event.preventDefault();
  });
  renderOptions();
  return {
    values: () => [...ids],
    reset: () => { ids.clear(); search.value = ''; renderOptions(); setOpen(false, false); },
  };
}
