import { authenticatedFetch, readError } from '../auth.js';

const STATUSES = [
  'На рассмотрении',
  'Принято',
  'Отклонено',
  'Реализовано',
];

const STATUS_CLASSES = {
  'На рассмотрении': 'status-pending',
  Принято: 'status-accepted',
  Отклонено: 'status-rejected',
  Реализовано: 'status-implemented',
};

export async function initSuggestionsPage(account) {
  const isAdmin = account?.role === 'admin';

  const form = document.getElementById('suggestion-form');
  const authorInput = document.getElementById('suggestion-author');
  const categoryInput = document.getElementById('suggestion-category');
  const titleInput = document.getElementById('suggestion-title');
  const contentInput = document.getElementById('suggestion-content');
  const submitBtn = document.getElementById('submit-suggestion-btn');
  const formError = document.getElementById('suggestion-form-error');
  const noticeEl = document.getElementById('suggestions-notice');
  const filterBar = document.getElementById('suggestions-category-filters');
  const listEl = document.getElementById('suggestions-list');

  if (!listEl) return;

  let activeCategory = '';
  let loadVersion = 0;

  function showNotice(message, type = 'info') {
    if (!noticeEl) return;
    noticeEl.hidden = false;
    noticeEl.className = `suggestions-notice${type === 'success' ? ' is-success' : type === 'error' ? ' is-error' : ''}`;
    noticeEl.textContent = message;
  }

  function showFormError(message) {
    if (!formError) return;
    if (!message) {
      formError.hidden = true;
      formError.textContent = '';
      return;
    }
    formError.hidden = false;
    formError.textContent = message;
  }

  function formatDate(value) {
    if (!value) return '';
    const date = new Date(value);
    if (Number.isNaN(date.getTime())) return '';
    return date.toLocaleDateString('ru-RU', {
      day: '2-digit',
      month: 'long',
      year: 'numeric',
    });
  }

  form?.addEventListener('submit', async (event) => {
    event.preventDefault();

    const authorName = authorInput.value.trim();
    const category = categoryInput.value;
    const title = titleInput.value.trim();
    const content = contentInput.value.trim();

    if (title.length < 3) {
      showFormError('Заголовок должен содержать минимум 3 символа.');
      return;
    }
    if (content.length < 5) {
      showFormError('Текст предложения должен содержать минимум 5 символов.');
      return;
    }

    showFormError('');
    submitBtn.disabled = true;

    try {
      const fetchFn = account ? authenticatedFetch : fetch;
      const response = await fetchFn('/api/suggestions', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          author_name: authorName || null,
          category,
          title,
          content,
        }),
      });

      if (!response.ok) {
        throw new Error(
          await readError(response, 'Не удалось отправить предложение.'),
        );
      }

      form.reset();
      showNotice('Предложение успешно добавлено на доску!', 'success');
      await loadSuggestions();
    } catch (error) {
      showFormError(error.message || 'Ошибка соединения с сервером.');
    } finally {
      submitBtn.disabled = false;
    }
  });

  filterBar?.querySelectorAll('.category-filter-btn').forEach((btn) => {
    btn.addEventListener('click', () => {
      filterBar
        .querySelectorAll('.category-filter-btn')
        .forEach((b) => b.classList.remove('active'));
      btn.classList.add('active');
      activeCategory = btn.dataset.category || '';
      loadSuggestions();
    });
  });

  function createSuggestionCard(item) {
    const card = document.createElement('article');
    card.className = 'suggestion-card';
    card.dataset.id = String(item.id);

    const top = document.createElement('div');
    top.className = 'suggestion-card-top';

    const meta = document.createElement('div');
    meta.className = 'suggestion-meta';

    const categoryBadge = document.createElement('span');
    categoryBadge.className = 'suggestion-category-badge';
    categoryBadge.textContent = item.category;

    const authorSpan = document.createElement('span');
    authorSpan.className = 'suggestion-author';
    authorSpan.textContent = `Автор: ${item.author_name || 'Анонимно'}`;

    const dateSpan = document.createElement('span');
    dateSpan.className = 'suggestion-date';
    dateSpan.textContent = formatDate(item.created_at);

    meta.append(categoryBadge, authorSpan, dateSpan);

    const statusBadge = document.createElement('span');
    statusBadge.className = `suggestion-status-badge ${STATUS_CLASSES[item.status] || 'status-pending'}`;
    statusBadge.textContent = item.status;

    top.append(meta, statusBadge);

    const title = document.createElement('h3');
    title.className = 'suggestion-title';
    title.textContent = item.title;

    const content = document.createElement('p');
    content.className = 'suggestion-content';
    content.textContent = item.content;

    card.append(top, title, content);

    if (isAdmin) {
      const modPanel = document.createElement('div');
      modPanel.className = 'suggestion-moderation';

      const controls = document.createElement('div');
      controls.className = 'suggestion-mod-controls';

      const selectId = `suggestion-status-${item.id}`;
      const label = document.createElement('label');
      label.htmlFor = selectId;
      label.textContent = 'Статус:';

      const select = document.createElement('select');
      select.id = selectId;
      select.className = 'suggestion-mod-select';
      for (const statusValue of STATUSES) {
        const option = document.createElement('option');
        option.value = statusValue;
        option.textContent = statusValue;
        option.selected = item.status === statusValue;
        select.append(option);
      }

      const saveBtn = document.createElement('button');
      saveBtn.type = 'button';
      saveBtn.className = 'btn-mod-save';
      saveBtn.textContent = 'Обновить статус';
      saveBtn.addEventListener('click', () =>
        handleStatusChange(item.id, select.value, saveBtn),
      );

      controls.append(label, select, saveBtn);

      const deleteBtn = document.createElement('button');
      deleteBtn.type = 'button';
      deleteBtn.className = 'btn-mod-delete';
      deleteBtn.textContent = 'Удалить';
      deleteBtn.addEventListener('click', () =>
        handleDelete(item.id, deleteBtn),
      );

      modPanel.append(controls, deleteBtn);
      card.append(modPanel);
    }

    return card;
  }

  async function handleStatusChange(suggestionId, newStatus, btn) {
    btn.disabled = true;
    try {
      const response = await authenticatedFetch(
        `/api/suggestions/${suggestionId}/status`,
        {
          method: 'PATCH',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ status: newStatus }),
        },
      );

      if (!response.ok) {
        throw new Error(
          await readError(response, 'Не удалось обновить статус.'),
        );
      }

      showNotice('Статус предложения обновлён.', 'success');
      await loadSuggestions();
    } catch (error) {
      showNotice(error.message || 'Ошибка при смене статуса.', 'error');
      btn.disabled = false;
    }
  }

  async function handleDelete(suggestionId, btn) {
    if (!confirm('Удалить это предложение?')) return;
    btn.disabled = true;
    try {
      const response = await authenticatedFetch(
        `/api/suggestions/${suggestionId}`,
        { method: 'DELETE' },
      );

      if (!response.ok) {
        throw new Error(
          await readError(response, 'Не удалось удалить предложение.'),
        );
      }

      showNotice('Предложение удалено.', 'success');
      await loadSuggestions();
    } catch (error) {
      showNotice(error.message || 'Ошибка при удалении предложения.', 'error');
      btn.disabled = false;
    }
  }

  async function loadSuggestions() {
    const version = ++loadVersion;
    listEl.replaceChildren();
    const loading = document.createElement('div');
    loading.className = 'suggestions-empty';
    loading.textContent = 'Загрузка предложений...';
    listEl.append(loading);

    try {
      const params = new URLSearchParams();
      if (activeCategory) params.set('category', activeCategory);

      const url = params.toString()
        ? `/api/suggestions?${params.toString()}`
        : '/api/suggestions';

      const response = await fetch(url);
      if (!response.ok) {
        throw new Error(
          await readError(response, 'Не удалось загрузить предложения.'),
        );
      }

      const items = await response.json();
      if (version !== loadVersion || !listEl.isConnected) return;

      listEl.replaceChildren();

      if (!Array.isArray(items) || items.length === 0) {
        const empty = document.createElement('div');
        empty.className = 'suggestions-empty';
        empty.textContent = activeCategory
          ? `В категории «${activeCategory}» пока нет предложений.`
          : 'Предложений пока нет. Станьте первым, кто поделится идеей!';
        listEl.append(empty);
        return;
      }

      for (const item of items) {
        listEl.append(createSuggestionCard(item));
      }
    } catch (error) {
      if (version !== loadVersion) return;
      listEl.replaceChildren();
      const errBox = document.createElement('div');
      errBox.className = 'suggestions-empty';
      errBox.textContent =
        error.message || 'Не удалось загрузить доску предложений.';
      listEl.append(errBox);
    }
  }

  await loadSuggestions();
}
