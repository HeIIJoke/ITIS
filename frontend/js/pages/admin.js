import { renderNewsAdmin } from './admin-news.js';
import { authenticatedFetch, readError } from '../auth.js';
import { renderUserAdmin } from './auth.js';
import { initAdminTeachers } from './teachers/admin_teachers.js';

const labels = {
  guest: 'Гость',
  student: 'Студент',
  teacher: 'Преподаватель',
  admin: 'Администратор',
};

export async function renderAdminPanel(container, tab) {
  container.innerHTML = `<section class="portal-heading"><span>УПРАВЛЕНИЕ САЙТОМ</span><h1>Панель администратора</h1><p>Учётные записи, права доступа, преподаватели и новости</p></section>
    <nav class="admin-tabs" aria-label="Разделы панели администратора"></nav><div class="admin-content"></div>`;
  const nav = container.querySelector('.admin-tabs');
  const content = container.querySelector('.admin-content');
  for (const [key, title] of Object.entries({
    users: 'Управление пользователями',
    roles: 'Роли пользователей',
    teachers: 'Управление преподавателями',
    news: 'Управление новостями',
  })) {
    const link = document.createElement('a');
    link.href = `/admin/${key}`;
    link.dataset.link = '';
    link.textContent = title;
    if (tab === key) link.setAttribute('aria-current', 'page');
    nav.append(link);
  }
  if (tab === 'news') return renderNewsAdmin(content);
  if (tab === 'roles') return renderUserAdmin(content);
  if (tab === 'teachers') {
    const response = await fetch('/pages/teachers/admin_teachers.html');
    if (!response.ok) throw new Error('Шаблон недоступен');
    const html = new DOMParser().parseFromString(
      await response.text(),
      'text/html',
    );
    if (!content.isConnected) return;
    content.replaceChildren(
      html.querySelector('#teachers-admin-template').content.cloneNode(true),
    );
    return initAdminTeachers();
  }
  return renderAccounts(content);
}

async function renderAccounts(container) {
  container.innerHTML = `<section class="account-panel admin-accounts"><h2>Создание учётной записи</h2>
    <form id="create-account"><label>Логин<input name="login" required minlength="3" maxlength="50" autocomplete="off"></label>
    <label>Пароль<input name="password" type="password" required minlength="12" maxlength="128" autocomplete="new-password"></label>
    <label>Роль<select name="role"><option value="student">Студент</option><option value="teacher">Преподаватель</option><option value="guest">Гость</option></select></label>
    <button type="submit">Создать пользователя</button></form><p role="status"></p></section>
    <section class="portal-card"><h2>Список пользователей</h2><label>Поиск по логину <input id="account-filter" type="search" placeholder="Введите логин"></label><div class="admin-table-wrap"><table class="admin-table"><thead><tr><th>Логин</th><th>Роль</th><th>Состояние</th><th>Действие</th></tr></thead><tbody></tbody></table></div></section>`;
  const form = container.querySelector('form');
  const status = container.querySelector('[role="status"]');
  const filter = container.querySelector('#account-filter');
  const tbody = container.querySelector('tbody');
  let accounts = [];
  function draw() {
    tbody.replaceChildren();
    for (const user of accounts.filter((u) =>
      u.login.toLowerCase().includes(filter.value.toLowerCase()),
    )) {
      const row = tbody.insertRow();
      for (const text of [
        user.login,
        labels[user.role] || user.role,
        user.is_active ? 'Активен' : 'Отключён',
      ])
        row.insertCell().textContent = text;
      const cell = row.insertCell();
      if (user.role === 'admin') {
        cell.textContent = '—';
        continue;
      }
      const btn = document.createElement('button');
      btn.textContent = user.is_active ? 'Отключить' : 'Активировать';
      btn.type = 'button';
      cell.append(btn);
      btn.addEventListener('click', async () => {
        if (user.is_active && !confirm(`Отключить аккаунт ${user.login}?`))
          return;
        btn.disabled = true;
        try {
          const response = await authenticatedFetch(
            `/api/admin/users/state?${new URLSearchParams({ login: user.login })}`,
            {
              method: 'PATCH',
              headers: { 'Content-Type': 'application/json' },
              body: JSON.stringify({ is_active: !user.is_active }),
            },
          );
          if (!response.ok)
            throw new Error(
              await readError(response, 'Не удалось изменить состояние'),
            );
          await load();
          status.textContent = 'Состояние изменено.';
        } catch (error) {
          status.textContent = error.message;
        } finally {
          btn.disabled = false;
        }
      });
    }
  }
  async function load() {
    const response = await authenticatedFetch('/api/admin/users/list');
    if (!response.ok)
      throw new Error(
        await readError(response, 'Не удалось загрузить пользователей'),
      );
    accounts = await response.json();
    draw();
  }
  filter.addEventListener('input', draw);
  form.addEventListener('submit', async (event) => {
    event.preventDefault();
    const btn = form.querySelector('button');
    btn.disabled = true;
    try {
      const response = await authenticatedFetch('/api/admin/users', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(Object.fromEntries(new FormData(form))),
      });
      if (!response.ok)
        throw new Error(
          await readError(response, 'Не удалось создать пользователя'),
        );
      form.reset();
      await load();
      status.textContent = 'Пользователь создан.';
    } catch (error) {
      status.textContent = error.message;
    } finally {
      btn.disabled = false;
    }
  });
  try {
    await load();
  } catch (error) {
    status.textContent = error.message;
  }
}
