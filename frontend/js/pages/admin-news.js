import { authenticatedFetch, readError } from '../auth.js';

export async function renderNewsAdmin(container) {
  container.innerHTML = `<section class="portal-card news-admin-editor" hidden>
    <h2>Редактирование новости</h2>
    <form class="news-admin-form">
      <label>Заголовок<input name="title" required minlength="5" maxlength="150"></label>
      <label>Текст новости<textarea name="content" rows="10" required minlength="10"></textarea></label>
      <label>Категория<select name="category_id" required></select></label>
      <label class="news-admin-check"><input name="is_event" type="checkbox"> Выделенное событие</label>
      <img class="news-admin-preview" alt="Текущее изображение" hidden>
      <label>Заменить изображение<input type="file" name="image" accept="image/jpeg,image/png,image/webp"></label>
      <label class="news-admin-check"><input name="remove_image" type="checkbox"> Удалить текущее изображение (если новое не выбрано)</label>
      <div class="news-admin-actions"><button type="submit">Сохранить изменения</button><button type="button" class="news-admin-cancel">Отмена</button></div>
    </form></section>
    <section class="portal-card"><h2>Опубликованные новости</h2>
      <p role="status" aria-live="polite"></p><div class="news-admin-list"></div>
      <div class="news-admin-actions"><button type="button" class="news-prev">Назад</button><span class="news-page-number"></span><button type="button" class="news-next">Далее</button></div>
    </section>`;
  const editor = container.querySelector('.news-admin-editor');
  const form = editor.querySelector('form');
  const field = (name) => form.elements.namedItem(name);
  const preview = editor.querySelector('img');
  const status = container.querySelector('[role=status]');
  const list = container.querySelector('.news-admin-list');
  const prev = container.querySelector('.news-prev');
  const next = container.querySelector('.news-next');
  let page = 1,
    totalPages = 1,
    editing = null,
    busy = false;
  function lock(value) {
    busy = value;
    for (const control of container.querySelectorAll(
      'button,input,textarea,select',
    ))
      control.disabled = value;
    prev.disabled = value || page <= 1;
    next.disabled = value || page >= totalPages;
  }
  function reset() {
    editing = null;
    form.reset();
    editor.hidden = true;
    preview.hidden = true;
    preview.removeAttribute('src');
  }
  async function get(url) {
    const response = await fetch(url, { cache: 'no-store' });
    if (!response.ok)
      throw new Error(await readError(response, 'Не удалось загрузить данные'));
    return response.json();
  }
  function edit(item) {
    if (busy) return;
    form.reset();
    editing = item.id;
    field('title').value = item.title;
    field('content').value = item.content;
    field('category_id').value = item.category_id ?? '';
    field('is_event').checked = Boolean(item.is_event);
    preview.hidden = !item.image_url;
    if (item.image_url) preview.src = item.image_url;
    else preview.removeAttribute('src');
    editor.hidden = false;
    editor.scrollIntoView({ block: 'start' });
    field('title').focus();
  }
  async function load() {
    const data = await get(`/api/news?page=${page}&page_size=10`);
    totalPages = Math.max(1, data.total_pages);
    list.replaceChildren();
    if (!data.items.length) list.textContent = 'Новости не найдены.';
    for (const item of data.items) {
      const card = document.createElement('article');
      const title = document.createElement('h3');
      title.textContent = item.title;
      const meta = document.createElement('p');
      meta.textContent = item.category || 'Без категории';
      const actions = document.createElement('div');
      actions.className = 'news-admin-actions';
      const button = document.createElement('button');
      button.type = 'button';
      button.textContent = 'Редактировать';
      button.onclick = () => edit(item);
      actions.append(button);
      card.append(title, meta, actions);
      list.append(card);
    }
    container.querySelector('.news-page-number').textContent =
      `${page} / ${totalPages}`;
  }
  async function changePage(delta) {
    if (busy || page + delta < 1 || page + delta > totalPages) return;
    const old = page;
    page += delta;
    lock(true);
    try {
      await load();
    } catch (error) {
      page = old;
      status.textContent = error.message;
    } finally {
      lock(false);
    }
  }
  prev.onclick = () => changePage(-1);
  next.onclick = () => changePage(1);
  editor.querySelector('.news-admin-cancel').onclick = reset;
  form.onsubmit = async (event) => {
    event.preventDefault();
    if (busy || editing === null) return;
    const body = new FormData(form);
    body.set('title', field('title').value.trim());
    body.set('content', field('content').value.trim());
    body.set('is_event', String(field('is_event').checked));
    body.set('remove_image', String(field('remove_image').checked));
    if (!field('image').files.length) body.delete('image');
    lock(true);
    try {
      const response = await authenticatedFetch(`/api/news/${editing}`, {
        method: 'PUT',
        body,
      });
      if (!response.ok)
        throw new Error(
          await readError(response, 'Не удалось сохранить новость'),
        );
      reset();
      status.textContent = 'Новость обновлена.';
      await load();
    } catch (error) {
      status.textContent = error.message;
    } finally {
      lock(false);
    }
  };
  lock(true);
  try {
    const categories = await get('/api/news/categories');
    for (const category of categories)
      field('category_id').add(new Option(category.name, category.id));
    await load();
  } catch (error) {
    status.textContent = error.message;
  } finally {
    lock(false);
  }
}
