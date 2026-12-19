# Тестування

Лабораторна робота 07: unit та integration тести застосунку кадрового агентства «Крок» на **pytest**.
Автор: Данилюк Павло, група ІПЗ-21; стан проєкту — тег [`lab-07`](../../tree/lab-07).

## Запуск

```bash
pip install -r requirements.txt
pytest                      # усі тести
pytest -v                   # з назвою кожного тесту
pytest --cov --cov-report=term-missing    # з покриттям коду
```

Налаштування: `pytest.ini` (тести в `tests/`, корінь проєкту в `pythonpath`), `.coveragerc` (що не враховувати в покритті). Тести також запускаються автоматично в **GitHub Actions** (`.github/workflows/tests.yml`) після кожного push у `main` і для кожного Pull Request.

## Організація

| Файл | Тип | Що тестує |
|---|---|---|
| `tests/conftest.py` | fixtures | `app` — застосунок з **окремою тимчасовою базою** для кожного тесту (`tmp_path`), `client` — тестовий клієнт Flask, `auth_headers` — ключ API, `sample_data` — дві послуги, дві вакансії й адміністратор |
| `tests/test_validators.py` | unit | функції перевірки даних (`validators.py`) |
| `tests/test_models.py` | unit | функції бази даних (`models.py`) на тимчасовій базі |
| `tests/test_api.py` | integration | REST API v1 і v2 |
| `tests/test_pages.py` | integration | сторінки сайту, вхід, ролі, заявка |
| `tests/test_admin.py` | integration | адмін-панель |

Робоча база `db.sqlite` під час тестів не змінюється: fixture `app` підставляє шлях до тимчасового файлу через `app.config["DATABASE"]`.

Тести оформлено за схемою **AAA** (Arrange — підготовка даних, Act — дія, Assert — перевірка); у коротких тестах кроки злиті в один-два рядки. Для однотипних перевірок використано **`@pytest.mark.parametrize`**: один тест виконується з кількома наборами даних.

Усього: **76 тестових функцій, 145 випадків** з урахуванням параметризації (68 unit, 77 integration).

## Unit тести

| Тест | Файл | Випадків | Що перевіряє | Очікуваний результат |
|---|---|---|---|---|
| `test_parse_number` | `test_validators.py` | 7 | рядок → число: пробіли, кома, порожній рядок, текст, None | число або None |
| `test_parse_number_integer_rejects_fractions_and_bool` | `test_validators.py` | 4 | ціле число: 10.5 і True не приймаються | 10 або None |
| `test_valid_emails` | `test_validators.py` | 2 | коректні email | True |
| `test_invalid_emails` | `test_validators.py` | 5 | порожній, без @, без домену, з пробілом | False |
| `test_is_phone` | `test_validators.py` | 6 | формати телефону й короткі/текстові значення | True / False |
| `test_valid_feedback_has_no_errors` | `test_validators.py` | 1 | коректний відгук, пробіли обрізаються | помилок немає |
| `test_empty_feedback_gives_three_errors` | `test_validators.py` | 1 | порожній відгук (граничний випадок) | 3 помилки |
| `test_too_long_feedback_is_error` | `test_validators.py` | 1 | відгук 2001 символ (граничний випадок) | помилка «завелике» |
| `test_valid_service` | `test_validators.py` | 1 | ціна з комою «15000,50», іконка за замовчуванням | 15000.5, 📌 |
| `test_correct_service_prices` | `test_validators.py` | 3 | ціни 0, 9.99, 1 000 000 (межі діапазону) | помилок немає |
| `test_wrong_service_prices` | `test_validators.py` | 4 | ціни −1, текст, 1 000 001, відсутня | відповідна помилка |
| `test_empty_service_name_is_error` | `test_validators.py` | 1 | назва з самих пробілів | 1 помилка |
| `test_valid_vacancy` | `test_validators.py` | 1 | коректна вакансія, чекбокс «on» | is_active = 1 |
| `test_vacancy_min_salary_greater_than_max_is_error` | `test_validators.py` | 1 | мінімальна зарплата більша за максимальну | помилка |
| `test_vacancy_equal_salaries_allowed` | `test_validators.py` | 1 | мінімум = максимум (граничний випадок) | помилок немає |
| `test_vacancy_unknown_employment_is_error` | `test_validators.py` | 1 | невідомий тип зайнятості | помилка |
| `test_valid_candidate_without_vacancy` | `test_validators.py` | 1 | кандидат без вакансії | vacancy_id = None |
| `test_invalid_candidate_field` | `test_validators.py` | 7 | по одному хибному полю: ПІБ з одного слова, email, телефон, порожня посада, стаж −1 і 61, текст замість зарплати | рівно 1 помилка |
| `test_candidate_experience_bounds` | `test_validators.py` | 2 | стаж 0 і 60 (межі) | помилок немає |
| `test_order_requires_company_email_phone` | `test_validators.py` | 1 | порожні контакти замовлення | 3 помилки |
| `test_order_comment_is_truncated` | `test_validators.py` | 1 | коментар 5000 символів | обрізано до 1000 |
| `test_order_total_uses_prices_and_quantities` | `test_models.py` | 1 | сума замовлення 2×15000 + 3×2500 | 37500 |
| `test_create_order_saves_price_at_order_time` | `test_models.py` | 1 | ціну послуги змінено після замовлення | у замовленні стара ціна |
| `test_empty_order_is_error` | `test_models.py` | 1 | порожня заявка | ValueError |
| `test_service_in_order_cannot_be_deleted` | `test_models.py` | 1 | видалення послуги із замовлення | IntegrityError (RESTRICT) |
| `test_deleting_vacancy_keeps_candidate` | `test_models.py` | 1 | видалення вакансії | кандидат лишається, vacancy_id = NULL |
| `test_password_is_hashed_and_checked` | `test_models.py` | 1 | пароль у базі, вхід з іншим регістром email, хибний пароль | хеш, вхід є / немає |
| `test_duplicate_email_is_rejected` | `test_models.py` | 1 | повторна реєстрація того самого email | IntegrityError |
| `test_search_vacancies` | `test_models.py` | 8 | пошук: без фільтрів, «бух», «БУХ», «python», «it-комп», місто, зарплата | кількість знайдених |
| `test_unknown_order_status_is_error` | `test_models.py` | 1 | невідомий статус замовлення | ValueError |

## Integration тести

| Тест | Файл | Випадків | Що перевіряє | Очікуваний результат |
|---|---|---|---|---|
| `test_get_services_empty` | `test_api.py` | 1 | GET /api/v1/services на порожній базі | 200, [] |
| `test_create_service_then_get` | `test_api.py` | 1 | POST послуги, потім GET за заголовком Location | 201, 200 |
| `test_create_service_without_key_returns_401` | `test_api.py` | 1 | POST без X-API-Key | 401 |
| `test_create_invalid_service_returns_400` | `test_api.py` | 3 | POST з хибними полями | 400, кількість details |
| `test_not_json_body_returns_400` | `test_api.py` | 1 | тіло не JSON | 400 |
| `test_unknown_resource_returns_404_json` | `test_api.py` | 4 | неіснуючі послуга, вакансія (v1, v2), адреса | 404, JSON |
| `test_delete_service_used_in_order_returns_409` | `test_api.py` | 1 | DELETE послуги із замовлення | 409 |
| `test_create_order_counts_total_from_database` | `test_api.py` | 1 | POST /api/v1/orders | 201, сума 32500 |
| `test_order_with_bad_items_returns_400` | `test_api.py` | 5 | items: порожній, неіснуюча послуга, 0, true, не список | 400 |
| `test_candidate_for_vacancy` | `test_api.py` | 1 | POST резюме на вакансію + пошук «іван» | 201, знайдено 1 |
| `test_candidates_list_requires_key` | `test_api.py` | 1 | GET /api/v1/candidates без ключа | 401 |
| `test_patch_vacancy_changes_only_given_field` | `test_api.py` | 1 | PATCH лише salary_max | 200, інші поля незмінні |
| `test_vacancy_filter_rejects_bad_salary` | `test_api.py` | 1 | ?min_salary=abc | 400 |
| `test_v2_pagination_meta` | `test_api.py` | 1 | GET /api/v2/vacancies?per_page=1&page=2 | meta, валюта UAH |
| `test_v2_bad_pagination_returns_400` | `test_api.py` | 3 | page=0, per_page=51, per_page=abc | 400 |
| `test_feedback_list_hides_email` | `test_api.py` | 1 | GET відгуків | email не повертається |
| `test_wrong_method_returns_405_json` | `test_api.py` | 1 | DELETE /api/v1/feedback | 405, JSON |
| `test_admin_session_gives_api_access` | `test_api.py` | 1 | доступ адміністратора через сесію сайту | 200 |
| `test_health` | `test_api.py` | 1 | GET /health | status ok |
| `test_put_service_errors` | `test_api.py` | 1 | PUT/DELETE: 404, не JSON, порожня назва | 404, 400 |
| `test_vacancy_create_and_delete` | `test_api.py` | 1 | повний цикл вакансії й помилки | 201, 400, 204, 404 |
| `test_candidate_errors` | `test_api.py` | 1 | помилки резюме і PATCH кандидата | 400, 404, 200 |
| `test_orders_for_admin` | `test_api.py` | 1 | список, деталі, статус замовлень | 200, 404, 400 |
| `test_feedback_api_errors` | `test_api.py` | 1 | хибні відгуки | 400 |
| `test_v2_services_and_index` | `test_api.py` | 1 | послуги v2, параметри, перелік версій | 200, 400 |
| `test_public_pages_open` | `test_pages.py` | 12 | 12 публічних сторінок | 200 |
| `test_unknown_page_returns_html_404` | `test_pages.py` | 1 | неіснуюча сторінка сайту | 404, HTML |
| `test_admin_panel_redirects_guest_to_login` | `test_pages.py` | 1 | гість відкриває /admin/ | 302 на /login |
| `test_client_cannot_open_admin_panel` | `test_pages.py` | 1 | клієнт відкриває /admin/ | повідомлення про заборону |
| `test_login_does_not_redirect_to_other_site` | `test_pages.py` | 1 | вхід з ?next=//evil.example | переадресація на / |
| `test_checkout_creates_order_in_client_history` | `test_pages.py` | 1 | реєстрація → заявка → оформлення → кабінет | замовлення в історії |
| `test_feedback_form_validation` | `test_pages.py` | 1 | форма відгуку: хибна і правильна | 400, 200 |
| `test_resume_form` | `test_pages.py` | 1 | форма резюме: хибна і правильна | помилка, «Резюме отримано» |
| `test_cart_update_and_empty_checkout` | `test_pages.py` | 1 | зміна кількості в заявці, оформлення порожньої | 45 000 грн, «Заявка порожня» |
| `test_wrong_password_and_logout` | `test_pages.py` | 1 | хибний пароль, вихід | повідомлення |
| `test_admin_pages_open` | `test_admin.py` | 7 | 7 сторінок адмін-панелі | 200 |
| `test_admin_unknown_record_404` | `test_admin.py` | 4 | неіснуючі записи в адмін-панелі | 404 |
| `test_service_create_edit_delete` | `test_admin.py` | 1 | створення, редагування, видалення послуги | зміни в базі |
| `test_service_form_shows_errors` | `test_admin.py` | 1 | форма послуги з помилками | повідомлення |
| `test_vacancy_create_edit_delete` | `test_admin.py` | 1 | вакансія: створення, приховування, видалення | прихована не в пошуку |
| `test_vacancy_form_shows_errors` | `test_admin.py` | 1 | форма вакансії з помилками | повідомлення |
| `test_candidate_lifecycle` | `test_admin.py` | 1 | кандидат: додавання, статус, хибний статус, пошук, видалення | зміни в базі |
| `test_candidate_with_unknown_vacancy_is_rejected` | `test_admin.py` | 1 | кандидат з неіснуючою вакансією | помилка |
| `test_order_status_and_delete` | `test_admin.py` | 1 | статус замовлення, хибний статус, видалення | повідомлення |
| `test_feedback_delete` | `test_admin.py` | 1 | видалення відгуку | повідомлення |
| `test_used_service_cannot_be_deleted_from_admin` | `test_admin.py` | 1 | видалення послуги із замовлення в адмін-панелі | «Не можна видалити» |

Перевірено і **позитивні**, і **негативні** сценарії: некоректні дані (400), відсутній ключ (401), неіснуючий ресурс (404), непідтримуваний метод (405), конфлікт (409); **граничні випадки**: порожні рядки, нуль, межі діапазонів (0 і 60 років стажу, ціна 0 і 1 000 000), рівні мінімальна й максимальна зарплати, дуже довгий текст.

## Помилка, знайдена тестами

Тест `test_search_vacancies` з запитом «бух» не знайшов вакансію «Бухгалтер». Причина: оператор `LIKE` в SQLite не враховує регістр лише для латиниці, тож пошук кирилицею з малої літери на сайті й в API не працював. Виправлення: у `models.get_db()` зареєстровано власну SQL-функцію `lower_text` (Python `str.lower()` правильно працює з кирилицею), а пошук порівнює `lower_text(title) LIKE ?` із запитом у нижньому регістрі. До тесту додано випадки «БУХ», «python», «it-комп».

## Результат запуску

```
$ pytest -q
145 passed in 33.60s
```

Запуск `pytest -v --cov` у GitHub Actions (Ubuntu, Python 3.13) для Pull Request #5 — усі 145 тестів пройдено ([журнал запуску](https://github.com/diablozero/opi-hr-agency/actions/runs/50489360635)):

![pytest -v у GitHub Actions](lab-reports/img/lab07/github-actions-pytest.jpg)

## Покриття коду

```
______________ coverage: platform win32, python 3.13.14-final-0 _______________

Name                   Stmts   Miss  Cover
------------------------------------------
app.py                    61      7    89%
models.py                164      2    99%
routes\__init__.py         8      0   100%
routes\admin.py          139      0   100%
routes\api_common.py      36      0   100%
routes\api_v1.py         197      5    97%
routes\api_v2.py          34      1    97%
routes\auth.py            67      4    94%
routes\catalog.py         63      8    87%
routes\feedback.py        13      0   100%
routes\pages.py           15      0   100%
routes\vacancies.py       25      1    96%
swagger_config.py          3      0   100%
validators.py            110      6    95%
------------------------------------------
TOTAL                    935     34    96%
145 passed in 33.60s
```

Не покриті переважно рядки обробки рідкісних помилок (500, недоступна база в `/health`) і запуск сервера (`if __name__ == "__main__"`).

## Лабораторна 09: нові тести

Додано 47 тестових функцій (75 випадків), разом **123 функції, 220 випадків**, покриття **97%**.

| Файл | Що перевіряє |
|---|---|
| `tests/test_lab09.py` | нові функції: сторінка вакансії (опис, схожі, екранування HTML), сортування й пагінація (зокрема некоректні номери сторінок), кнопки обраних, статистика (у тому числі на порожній базі), експорт CSV (BOM, фільтри, захист від CSV-ін'єкції), історія статусів кандидата, міграція старої бази; **регресійні тести** для кожної виправленої помилки |
| `tests/test_security.py` | CSRF (форма без токена, з чужим токеном, з правильним; токен є в кожній POST-формі; API не зачеплено), обмеження частоти (вікно, блокування входу, скидання після успішного входу, 429 для API з `Retry-After`), заголовки безпеки, прапорці cookie, безпечна переадресація, сторінка 500 без технічних деталей |

Регресійні тести відтворюють помилки, знайдені під час аналізу застосунку в лабораторній 09:

| Помилка | Тест |
|---|---|
| пошук «%» або «_» знаходив усі вакансії | `test_bug_like_wildcards_are_literal`, `test_bug_like_wildcard_still_found_literally` |
| id більший за 2^63 − 1 в адресі давав помилку 500 | `test_bug_huge_id_is_404_not_500` (6 адрес) |
| величезна «зарплата від» давала помилку 500 | `test_bug_huge_min_salary_not_500` (сайт, API v1, v2) |
| апостроф у назві ламав підтвердження видалення | `test_bug_delete_confirmation_not_inside_javascript` |
| `next=/\evil.com` переадресовував на чужий сайт | `test_safe_next` |

Окремо в GitHub Actions перед тестами запускається лінтер `ruff check .`.

## Висновки

Написано 76 тестових функцій (145 випадків): unit тести для валідації та роботи з базою і integration тести для API, сторінок і адмін-панелі. Кожен тест працює з власною тимчасовою базою, тож тести незалежні й не змінюють робочих даних. Покриття коду — 96%. Тести виявили реальну помилку в пошуку кирилицею, яку виправлено, а запуск у GitHub Actions перевіряє кожну зміну автоматично.
