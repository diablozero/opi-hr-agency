"""Створює postman/postman_collection.json і перевіряє колекцію на запущеному сервері.

Запуск (сервер має працювати зі свіжими тестовими даними: python seed_data.py):
    python tools/build_postman.py                  # лише створити колекцію
    python tools/build_postman.py --run            # створити й прогнати запити, звіт - postman/results.md
"""
import json
import sys
import urllib.error
import urllib.request

BASE = "http://127.0.0.1:5000/api"
KEY = "dev-api-key"

# (папка, назва, метод, шлях, тіло, потрібен ключ, очікуваний код, додаткова перевірка JS)
CASES = [
    ("Послуги", "Список послуг", "GET", "/v1/services", None, False, 200, 'pm.expect(pm.response.json()).to.be.an("array");'),
    ("Послуги", "Одна послуга", "GET", "/v1/services/1", None, False, 200, 'pm.expect(pm.response.json()).to.include.keys("id", "name", "price");'),
    ("Послуги", "Неіснуюча послуга → 404", "GET", "/v1/services/9999", None, False, 404, 'pm.expect(pm.response.json()).to.have.property("error");'),
    ("Послуги", "Створити без ключа → 401", "POST", "/v1/services", {"name": "Тест", "price": 100}, False, 401, None),
    ("Послуги", "Створити з порожньою назвою → 400", "POST", "/v1/services", {"name": "", "price": -1}, True, 400, 'pm.expect(pm.response.json().details).to.have.lengthOf(2);'),
    ("Послуги", "Створити послугу → 201", "POST", "/v1/services", {"name": "Тестова послуга", "description": "Створена з Postman", "price": 1000, "icon": "🧪"}, True, 201,
     'pm.collectionVariables.set("serviceId", pm.response.json().id);'),
    ("Послуги", "Оновити послугу (PUT) → 200", "PUT", "/v1/services/{{serviceId}}", {"name": "Тестова послуга 2", "price": 1500}, True, 200, 'pm.expect(pm.response.json().price).to.eql(1500);'),
    ("Послуги", "Видалити послугу → 204", "DELETE", "/v1/services/{{serviceId}}", None, True, 204, None),
    ("Послуги", "Видалити послугу із замовлення → 409", "DELETE", "/v1/services/1", None, True, 409, None),
    ("Вакансії", "Пошук: Луцьк, від 27 000", "GET", "/v1/vacancies?city=Луцьк&min_salary=27000", None, False, 200, 'pm.expect(pm.response.json()).to.have.lengthOf(3);'),
    ("Вакансії", "Некоректна min_salary → 400", "GET", "/v1/vacancies?min_salary=abc", None, False, 400, None),
    ("Вакансії", "Одна вакансія", "GET", "/v1/vacancies/2", None, False, 200, None),
    ("Вакансії", "Неіснуюча вакансія → 404", "GET", "/v1/vacancies/9999", None, False, 404, None),
    ("Вакансії", "Створити вакансію → 201", "POST", "/v1/vacancies", {"title": "Юрист", "company": "Банк", "city": "Луцьк", "salary_min": 30000, "salary_max": 40000, "employment": "повна зайнятість"}, True, 201,
     'pm.collectionVariables.set("vacancyId", pm.response.json().id);'),
    ("Вакансії", "Мін. зарплата більша за макс. → 400", "POST", "/v1/vacancies", {"title": "Юрист", "company": "Банк", "city": "Луцьк", "salary_min": 50000, "salary_max": 1000, "employment": "повна зайнятість"}, True, 400, None),
    ("Вакансії", "Змінити зарплату (PATCH) → 200", "PATCH", "/v1/vacancies/{{vacancyId}}", {"salary_max": 45000}, True, 200, 'pm.expect(pm.response.json().salary_max).to.eql(45000);'),
    ("Вакансії", "Видалити вакансію → 204", "DELETE", "/v1/vacancies/{{vacancyId}}", None, True, 204, None),
    ("Кандидати", "Надіслати резюме → 201", "POST", "/v1/candidates", {"full_name": "Іваненко Іван", "email": "ivan@example.com", "phone": "+380501112233", "position": "Бухгалтер", "experience": 4, "expected_salary": 27000, "vacancy_id": 2}, False, 201,
     'pm.collectionVariables.set("candidateId", pm.response.json().id);'),
    ("Кандидати", "Резюме з помилками → 400", "POST", "/v1/candidates", {"full_name": "Іван", "email": "не-email", "phone": "1", "position": "", "experience": -1, "expected_salary": "багато"}, False, 400,
     'pm.expect(pm.response.json().details.length).to.be.above(4);'),
    ("Кандидати", "Список без ключа → 401", "GET", "/v1/candidates", None, False, 401, None),
    ("Кандидати", "Пошук кандидатів", "GET", "/v1/candidates?q=Іван", None, True, 200, None),
    ("Кандидати", "Змінити статус → 200", "PATCH", "/v1/candidates/{{candidateId}}", {"status": "Співбесіда"}, True, 200, 'pm.expect(pm.response.json().status).to.eql("Співбесіда");'),
    ("Кандидати", "Невідомий статус → 400", "PATCH", "/v1/candidates/{{candidateId}}", {"status": "Щось"}, True, 400, None),
    ("Замовлення", "Оформити замовлення → 201", "POST", "/v1/orders", {"company": "ТОВ «Тест»", "email": "hr@test.example", "phone": "+380501112233", "items": [{"service_id": 1, "quantity": 2}, {"service_id": 3, "quantity": 1}]}, False, 201,
     'pm.expect(pm.response.json().total_price).to.eql(32500);\npm.collectionVariables.set("orderId", pm.response.json().id);'),
    ("Замовлення", "Неіснуюча послуга → 400", "POST", "/v1/orders", {"company": "ТОВ", "email": "hr@test.example", "phone": "+380501112233", "items": [{"service_id": 9999, "quantity": 1}]}, False, 400, None),
    ("Замовлення", "Список замовлень", "GET", "/v1/orders", None, True, 200, None),
    ("Замовлення", "Замовлення з позиціями", "GET", "/v1/orders/{{orderId}}", None, True, 200, 'pm.expect(pm.response.json().items).to.have.lengthOf(2);'),
    ("Замовлення", "Змінити статус → 200", "PATCH", "/v1/orders/{{orderId}}", {"status": "В роботі"}, True, 200, None),
    ("Відгуки", "Список відгуків (без email)", "GET", "/v1/feedback", None, False, 200, 'pm.expect(pm.response.json()[0]).to.not.have.property("email");'),
    ("Відгуки", "Залишити відгук → 201", "POST", "/v1/feedback", {"name": "Ольга", "email": "olga@example.com", "message": "Дякуємо!"}, False, 201, None),
    ("Відгуки", "Непідтримуваний метод → 405", "DELETE", "/v1/feedback", None, False, 405, None),
    ("Версія 2", "Вакансії з пагінацією", "GET", "/v2/vacancies?per_page=2&page=2", None, False, 200,
     'const meta = pm.response.json().meta;\npm.expect(meta.page).to.eql(2);\npm.expect(meta.per_page).to.eql(2);'),
    ("Версія 2", "per_page завеликий → 400", "GET", "/v2/vacancies?per_page=100", None, False, 400, None),
    ("Версія 2", "Вакансія у форматі v2", "GET", "/v2/vacancies/1", None, False, 200, 'pm.expect(pm.response.json().data.salary.currency).to.eql("UAH");'),
]


def build() -> dict:
    folders = {}
    for folder, name, method, path, body, key, code, extra in CASES:
        test = [f'pm.test("Статус {code}", function () {{ pm.response.to.have.status({code}); }});']
        if extra:
            test.append('pm.test("Перевірка вмісту", function () {\n' + extra + '\n});')
        headers = [{"key": "Content-Type", "value": "application/json"}] if body is not None else []
        if key:
            headers.append({"key": "X-API-Key", "value": "{{apiKey}}"})
        request = {"method": method, "header": headers, "url": "{{baseUrl}}" + path}
        if body is not None:
            request["body"] = {"mode": "raw", "raw": json.dumps(body, ensure_ascii=False, indent=2),
                               "options": {"raw": {"language": "json"}}}
        folders.setdefault(folder, []).append({
            "name": f"{method} {path.split('?')[0]} — {name}", "request": request,
            "event": [{"listen": "test", "script": {"type": "text/javascript", "exec": "\n".join(test).split("\n")}}]})
    return {
        "info": {"name": "Кадрове агентство «Крок» — REST API (лабораторна 05)",
                 "description": "Перед запуском: python seed_data.py (свіжа база) і flask --app app run. "
                                "Запускайте колекцію цілком (Run collection): змінні serviceId, vacancyId, candidateId, "
                                "orderId зберігаються автоматично.",
                 "schema": "https://schema.getpostman.com/json/collection/v2.1.0/collection.json"},
        "variable": [{"key": "baseUrl", "value": BASE}, {"key": "apiKey", "value": KEY}],
        "item": [{"name": folder, "item": items} for folder, items in folders.items()],
    }


def run(collection: dict) -> list:
    """Виконує запити колекції по черзі (як Run collection) і повертає результати."""
    variables, rows = {"baseUrl": BASE, "apiKey": KEY}, []
    for folder in collection["item"]:
        for item, case in zip(folder["item"], [c for c in CASES if c[0] == folder["name"]]):
            req = item["request"]
            url = req["url"]
            for k, v in variables.items():
                url = url.replace("{{" + k + "}}", str(v))
            body = req.get("body", {}).get("raw")
            headers = {h["key"]: h["value"].replace("{{apiKey}}", KEY) for h in req["header"]}
            r = urllib.request.Request(urllib.parse.quote(url, safe=":/?&=%"), data=body.encode() if body else None,
                                       headers=headers, method=req["method"])
            try:
                with urllib.request.urlopen(r) as resp:
                    code, text = resp.status, resp.read().decode()
            except urllib.error.HTTPError as e:
                code, text = e.code, e.read().decode()
            data = json.loads(text) if text else None
            for var in ("serviceId", "vacancyId", "candidateId", "orderId"):
                if f'"{var}"' in "".join(item["event"][0]["script"]["exec"]) and isinstance(data, dict):
                    variables[var] = data["id"]
            rows.append((folder["name"], item["name"], case[6], code, text[:120]))
    return rows


if __name__ == "__main__":
    import urllib.parse
    collection = build()
    with open("postman/postman_collection.json", "w", encoding="utf-8") as f:
        json.dump(collection, f, ensure_ascii=False, indent=2)
    print("Колекцію збережено:", sum(len(f["item"]) for f in collection["item"]), "запитів")
    if "--run" in sys.argv:
        rows = run(collection)
        passed = sum(expected == got for _, _, expected, got, _ in rows)
        lines = ["# Результати прогону колекції Postman", "",
                 f"Пройдено: **{passed} з {len(rows)}** (свіжа база, `python tools/build_postman.py --run`).", "",
                 "| Папка | Запит | Очікуваний код | Отриманий код | Результат |", "|---|---|---|---|---|"]
        lines += [f"| {f} | {n} | {e} | {g} | {'✅' if e == g else '❌'} |" for f, n, e, g, _ in rows]
        with open("postman/results.md", "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")
        print(f"Пройдено {passed} з {len(rows)}")
        for row in rows:
            if row[2] != row[3]:
                print("НЕ ЗБІГЛОСЯ:", row)
