// Спільні сценарії сайту (лабораторна 09): підтвердження дій, індикатор надсилання форм,
// закриття повідомлень, обрані вакансії. Підключається в base.html з атрибутом defer.
'use strict';

// Усе всередині блоку: імена не перетинаються зі скриптами окремих сторінок
{

// --- Підтвердження небезпечних дій: <form data-confirm="Видалити ...?">
document.addEventListener('submit', (event) => {
    const form = event.target;
    if (form.dataset.confirm && !window.confirm(form.dataset.confirm)) {
        event.preventDefault();
        return;
    }
    // Індикатор надсилання: кнопка блокується, щоб не надіслати форму двічі
    const button = form.querySelector('button[type="submit"][data-loading]');
    if (button && !event.defaultPrevented && form.method.toLowerCase() === 'post' && !form.dataset.ajax) {
        setTimeout(() => {          // після того, як браузер уже взяв дані форми
            button.disabled = true;
            button.dataset.text = button.textContent;
            button.textContent = button.dataset.loading;
        });
    }
});

// Повернення на сторінку кнопкою «Назад» показує її з кешу - розблоковуємо кнопки
window.addEventListener('pageshow', () => {
    document.querySelectorAll('button[data-text]').forEach((button) => {
        button.disabled = false;
        button.textContent = button.dataset.text;
    });
});

// --- Закриття повідомлень
document.querySelectorAll('[data-dismiss]').forEach((button) => {
    button.addEventListener('click', () => button.closest('[role="alert"], [role="status"]').remove());
});

// --- Обрані вакансії: зберігаються в localStorage браузера, реєстрація не потрібна
const Favorites = {
    key: 'krok-favorite-vacancies',
    read() {
        try {
            const ids = JSON.parse(localStorage.getItem(this.key) || '[]');
            return new Set(Array.isArray(ids) ? ids.map(String) : []);
        } catch {
            return new Set();           // пошкоджені дані не ламають сторінку
        }
    },
    save(ids) {
        localStorage.setItem(this.key, JSON.stringify([...ids]));
    },
    toggle(id) {
        const ids = this.read();
        ids.has(id) ? ids.delete(id) : ids.add(id);
        this.save(ids);
        return ids.has(id);
    },
};

function renderFavorite(button, active) {
    button.setAttribute('aria-pressed', String(active));
    button.title = active ? 'Прибрати з обраних' : 'Додати до обраних';
    button.classList.toggle('text-rose-500', active);
    button.classList.toggle('border-rose-300', active);
    button.classList.toggle('text-slate-400', !active);
    const label = button.querySelector('.favorite-label');
    if (label) label.textContent = active ? 'В обраних' : 'До обраних';
}

function updateFavoriteCounter() {
    const count = Favorites.read().size;
    document.querySelectorAll('[data-favorite-count]').forEach((el) => { el.textContent = count; });
}

const favoriteIds = Favorites.read();
document.querySelectorAll('[data-favorite]').forEach((button) => {
    renderFavorite(button, favoriteIds.has(button.dataset.favorite));
    button.addEventListener('click', () => {
        renderFavorite(button, Favorites.toggle(button.dataset.favorite));
        updateFavoriteCounter();
        applyFavoriteFilter();
    });
});

// Перемикач «Лише обрані» на сторінці вакансій
const onlyFavorites = document.getElementById('only-favorites');
function applyFavoriteFilter() {
    if (!onlyFavorites) return;
    const ids = Favorites.read();
    let visible = 0;
    document.querySelectorAll('[data-vacancy]').forEach((card) => {
        const show = !onlyFavorites.checked || ids.has(card.dataset.vacancy);
        card.hidden = !show;
        visible += show;
    });
    const empty = document.getElementById('favorites-empty');
    if (empty) empty.hidden = !(onlyFavorites.checked && visible === 0);
}
if (onlyFavorites) {
    onlyFavorites.addEventListener('change', applyFavoriteFilter);
}
updateFavoriteCounter();

// --- Мобільне меню
const menuButton = document.getElementById('menu-button');
if (menuButton) {
    const mobileMenu = document.getElementById('mobile-menu');
    const icon = document.getElementById('menu-icon');
    menuButton.addEventListener('click', () => {
        const open = mobileMenu.classList.toggle('hidden') === false;
        menuButton.setAttribute('aria-expanded', open);
        menuButton.setAttribute('aria-label', open ? 'Закрити меню' : 'Відкрити меню');
        icon.setAttribute('d', open ? 'M6 6l12 12M18 6L6 18' : 'M4 6h16M4 12h16M4 18h16');
    });
}
}
