// ============================================
// НАЛАШТУВАННЯ
// ============================================
// Сторінку віддає той самий Flask-сервер, що й API, тому достатньо відносних адрес (CORS не потрібен).
const FEEDBACK_URL = '/api/v1/feedback';
const VACANCIES_URL = '/api/v2/vacancies';
const PER_PAGE = 3;
const EMAIL_RE = /^[^@\s]+@[^@\s]+\.[^@\s]+$/;

const form = document.getElementById('addForm');
const list = document.getElementById('dataList');
const message = document.getElementById('message');
const loading = document.getElementById('loading');
const submitButton = document.getElementById('submitButton');
let vacancyPage = 1;

// ============================================
// ДОПОМІЖНІ ФУНКЦІЇ
// ============================================
function showLoading(show) {
    loading.classList.toggle('hidden', !show);
}

/** Повідомлення вгорі сторінки: type = 'success' або 'error'. Успіх ховається через 5 секунд. */
function showMessage(text, type) {
    message.textContent = text;
    message.className = 'mb-6 rounded-lg border px-4 py-3 ' + (type === 'error'
        ? 'border-red-300 bg-red-50 text-red-800'
        : 'border-emerald-300 bg-emerald-50 text-emerald-800');
    clearTimeout(showMessage.timer);
    if (type === 'success') {
        showMessage.timer = setTimeout(() => message.classList.add('hidden'), 5000);
    }
}

/** Текст помилки з відповіді сервера: {"error": "...", "details": [...]} */
async function getErrorText(response) {
    try {
        const data = await response.json();
        return [data.error, ...(data.details || [])].filter(Boolean).join(' ') || `Помилка ${response.status}`;
    } catch {
        return `Помилка сервера (${response.status})`;
    }
}

/** Створює елемент із текстом. textContent, а не innerHTML: текст користувача не виконається як HTML (захист від XSS). */
function element(tag, className, text) {
    const el = document.createElement(tag);
    if (className) el.className = className;
    if (text !== undefined) el.textContent = text;
    return el;
}

function formatMoney(value) {
    return value.toLocaleString('uk-UA') + ' грн';
}

// ============================================
// ВАЛІДАЦІЯ ФОРМИ (дублює перевірку на сервері, щоб помилку було видно одразу)
// ============================================
function validateForm(data) {
    const errors = {};
    if (!data.name) errors.name = "Вкажіть ім'я.";
    if (!EMAIL_RE.test(data.email)) errors.email = 'Вкажіть коректний email, наприклад name@example.com.';
    if (!data.message) errors.message = 'Напишіть відгук.';
    else if (data.message.length < 5) errors.message = 'Відгук має містити щонайменше 5 символів.';
    return errors;
}

function showFieldErrors(errors) {
    document.querySelectorAll('.field-error').forEach((p) => {
        const text = errors[p.dataset.for];
        p.textContent = text || '';
        p.classList.toggle('hidden', !text);
        const input = form.elements[p.dataset.for];
        input.classList.toggle('border-red-500', Boolean(text));
        input.setAttribute('aria-invalid', Boolean(text));
    });
}

// ============================================
// РОБОТА З API
// ============================================

/** GET /api/v1/feedback - отримати й показати всі відгуки */
async function loadFeedback() {
    showLoading(true);
    try {
        const response = await fetch(FEEDBACK_URL);
        if (!response.ok) throw new Error(await getErrorText(response));
        renderFeedback(await response.json());
    } catch (error) {
        // TypeError - сервер недоступний (немає мережі або Flask зупинено)
        list.replaceChildren(element('p', 'text-red-700', 'Не вдалося завантажити відгуки.'));
        showMessage(error instanceof TypeError ? 'Сервер недоступний. Перевірте, що застосунок запущено, і натисніть «Оновити».'
                                               : error.message, 'error');
    } finally {
        showLoading(false);
    }
}

/** POST /api/v1/feedback - додати відгук */
async function addFeedback(data) {
    submitButton.disabled = true;
    submitButton.textContent = 'Надсилаємо...';
    try {
        const response = await fetch(FEEDBACK_URL, {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify(data),
        });
        if (!response.ok) {
            showMessage(await getErrorText(response), 'error');
            return;
        }
        showMessage('Дякуємо! Відгук додано.', 'success');
        form.reset();
        updateCharCount();
        await loadFeedback();
    } catch (error) {
        showMessage("Не вдалося надіслати відгук: немає зв'язку із сервером.", 'error');
    } finally {
        submitButton.disabled = false;
        submitButton.textContent = 'Додати відгук';
    }
}

/** GET /api/v2/vacancies?page=&per_page=&city= - сторінка вакансій */
async function loadVacancies(page = 1) {
    const city = document.getElementById('cityFilter').value.trim();
    const params = new URLSearchParams({page, per_page: PER_PAGE});
    if (city) params.set('city', city);
    const box = document.getElementById('vacancyList');
    try {
        const response = await fetch(`${VACANCIES_URL}?${params}`);
        if (!response.ok) throw new Error(await getErrorText(response));
        const {data, meta} = await response.json();
        vacancyPage = meta.page;
        renderVacancies(data, meta);
    } catch (error) {
        box.replaceChildren(element('p', 'text-red-700', 'Не вдалося завантажити вакансії.'));
    }
}

// ============================================
// ВІДОБРАЖЕННЯ
// ============================================
function renderFeedback(items) {
    document.getElementById('feedbackCount').textContent = `(${items.length})`;
    if (items.length === 0) {
        list.replaceChildren(element('p', 'text-slate-600', 'Відгуків ще немає — будьте першим.'));
        return;
    }
    list.replaceChildren(...items.map((item) => {
        const card = element('article', 'bg-white rounded-xl shadow-sm p-4');
        card.append(element('p', 'text-slate-700', `«${item.message}»`),
                    element('p', 'text-sm text-slate-500 mt-2', `${item.name} · ${item.created_at.slice(0, 16)}`));
        return card;
    }));
}

function renderVacancies(items, meta) {
    const box = document.getElementById('vacancyList');
    box.replaceChildren(...(items.length ? items.map((v) => {
        const card = element('a', 'block bg-white rounded-xl shadow-sm p-4 hover:ring-2 hover:ring-brand');
        card.href = v.links.apply;
        const salary = v.salary.min === v.salary.max ? formatMoney(v.salary.min)
            : `${v.salary.min.toLocaleString('uk-UA')} – ${formatMoney(v.salary.max)}`;
        card.append(element('p', 'font-semibold', v.title),
                    element('p', 'text-sm text-slate-600', `${v.company} · ${v.city}`),
                    element('p', 'text-sm font-bold text-brand mt-1', salary));
        return card;
    }) : [element('p', 'text-slate-600', 'Вакансій не знайдено.')]));
    document.getElementById('pageInfo').textContent = `сторінка ${meta.page} з ${meta.pages} (усього ${meta.total})`;
    document.getElementById('prevPage').disabled = meta.page <= 1;
    document.getElementById('nextPage').disabled = meta.page >= meta.pages;
}

function updateCharCount() {
    document.getElementById('charCount').textContent = `${form.elements.message.value.length} / 2000`;
}

// ============================================
// ОБРОБНИКИ ПОДІЙ
// ============================================
form.addEventListener('submit', (event) => {
    event.preventDefault();                       // не перезавантажуємо сторінку
    const data = {
        name: form.elements.name.value.trim(),
        email: form.elements.email.value.trim(),
        message: form.elements.message.value.trim(),
    };
    const errors = validateForm(data);
    showFieldErrors(errors);
    if (Object.keys(errors).length === 0) {
        addFeedback(data);
    } else {
        showMessage('Виправте помилки у формі.', 'error');
    }
});
form.elements.message.addEventListener('input', updateCharCount);
document.getElementById('reloadButton').addEventListener('click', loadFeedback);
document.getElementById('cityButton').addEventListener('click', () => loadVacancies(1));
document.getElementById('cityFilter').addEventListener('keydown', (e) => { if (e.key === 'Enter') loadVacancies(1); });
document.getElementById('prevPage').addEventListener('click', () => loadVacancies(vacancyPage - 1));
document.getElementById('nextPage').addEventListener('click', () => loadVacancies(vacancyPage + 1));

// Завантаження даних при відкритті сторінки
loadFeedback();
loadVacancies();
