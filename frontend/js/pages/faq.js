export async function initFaqPage() {
  const list = document.getElementById('faq-list');
  const template = document.getElementById('faq-item-template');
  if (!list || !template) return;

  try {
    const response = await fetch('/data/faq.json', { cache: 'no-cache' });
    if (!response.ok) throw new Error(`FAQ: HTTP ${response.status}`);
    const questions = await response.json();
    if (!Array.isArray(questions) || !questions.every(item =>
      item && typeof item.question === 'string' && typeof item.answer === 'string')) {
      throw new Error('Некорректный формат faq.json');
    }

    const fragment = document.createDocumentFragment();
    for (const { question, answer } of questions) {
      const item = template.content.cloneNode(true);
      item.querySelector('.faq-question').textContent = question;
      item.querySelector('.faq-answer').textContent = answer;
      fragment.append(item);
    }
    if (!list.isConnected) return;
    list.replaceChildren(fragment);
    if (!questions.length) list.textContent = 'Вопросы пока не добавлены.';
  } catch (error) {
    if (list.isConnected) list.textContent = 'Не удалось загрузить вопросы. Попробуйте обновить страницу.';
    console.error(error);
  }
}
