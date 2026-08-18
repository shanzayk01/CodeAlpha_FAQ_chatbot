(() => {
  const form = document.getElementById('chat-form');
  const input = document.getElementById('message-input');
  const messages = document.getElementById('messages');
  const typing = document.getElementById('typing');
  const sendButton = document.getElementById('send-button');
  const startOver = document.getElementById('start-over');
  const suggestions = document.getElementById('suggestions');

  const welcomeText = 'Hi. What can I help you with today?';
  let sending = false;
  let history = [];

  function addMessage(text, role) {
    const article = document.createElement('article');
    article.className = `message ${role === 'user' ? 'user-message' : 'support-message'}`;
    const label = document.createElement('div');
    label.className = 'message-label';
    label.textContent = role === 'user' ? 'You' : 'Wayfarer Travel Desk';
    const bubble = document.createElement('div');
    bubble.className = 'message-bubble';
    bubble.textContent = String(text ?? '');
    article.append(label, bubble);
    messages.appendChild(article);
    messages.scrollTop = messages.scrollHeight;
  }

  function setSending(value) {
    sending = value;
    sendButton.disabled = value;
    input.disabled = value;
    typing.hidden = !value;
    if (value) messages.scrollTop = messages.scrollHeight;
  }

  function resizeInput() {
    input.style.height = 'auto';
    input.style.height = `${Math.min(input.scrollHeight, 130)}px`;
  }

  function remember(role, text) {
    history.push({ role, text: String(text ?? '').slice(0, 1200) });
    history = history.slice(-10);
  }

  async function ask(question) {
    const clean = question.trim();
    if (!clean || sending) return;

    const priorHistory = history.slice(-10);
    addMessage(clean, 'user');
    input.value = '';
    resizeInput();
    setSending(true);

    try {
      const response = await fetch('/api/chat', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ question: clean, history: priorHistory })
      });
      let data;
      try {
        data = await response.json();
      } catch (_) {
        throw new Error('The server returned an unreadable response.');
      }
      if (!response.ok || !data.ok) {
        throw new Error(data.error || 'Travel support could not answer right now.');
      }
      addMessage(data.answer, 'support');
      remember('user', clean);
      remember('assistant', data.answer);
    } catch (error) {
      addMessage(error.message || 'Travel support is temporarily unavailable. Please try again.', 'support');
    } finally {
      setSending(false);
      input.focus();
    }
  }

  form.addEventListener('submit', (event) => {
    event.preventDefault();
    ask(input.value);
  });
  input.addEventListener('input', resizeInput);
  input.addEventListener('keydown', (event) => {
    if (event.key === 'Enter' && !event.shiftKey) {
      event.preventDefault();
      form.requestSubmit();
    }
  });
  suggestions.addEventListener('click', (event) => {
    const button = event.target.closest('[data-question]');
    if (button) ask(button.dataset.question || button.textContent);
  });
  startOver.addEventListener('click', () => {
    history = [];
    messages.replaceChildren();
    addMessage(welcomeText, 'support');
    input.value = '';
    resizeInput();
    input.focus();
  });
  input.focus();
})();
