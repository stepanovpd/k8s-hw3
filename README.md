# User Service — Helm + Kubernetes

Домашнее задание по курсу (инфраструктурные паттерны):
RESTful CRUD-сервис на FastAPI + PostgreSQL, развёрнутый в Kubernetes через Helm.

## 🧱 Состав

- **Приложение**: FastAPI, SQLAlchemy, Alembic (миграции), psycopg2.
- **БД**: PostgreSQL (Helm-чарт `helmforge/postgresql`).
- **Оркестрация**: Helm-чарт `helm/user-service` с Deployment, Service, Ingress, ConfigMap, Job (миграции).
- **Доступ**: Ingress по хосту `arch.homework`.

## 📋 Требования

- Minikube (или любой k8s-кластер)
- `kubectl`, `helm` (>= 3.12)
- `docker`
- `newman` (для прогона Postman-коллекции)

## 🚀 Запуск

### 1. Подготовить кластер и Ingress-контроллер

```bash
minikube start
minikube addons enable ingress
```

Дождаться, пока поды `ingress-nginx-controller` перейдут в `Running`:

```bash
kubectl get pods -n ingress-nginx
```

### 2. Создать Secret с доступами к БД

Пароли хранятся в Secret в соответствии с заданием:

```bash
kubectl create secret generic postgres-credentials \
  --from-literal=user-password=postgres \
  --from-literal=postgres-password=postgres \
  --from-literal=POSTGRES_USER=postgres \
  --from-literal=POSTGRES_PASSWORD=postgres \
  --from-literal=POSTGRES_DB=userdb
```

### 3. Установить PostgreSQL через Helm

```bash
helm repo add helmforge https://repo.helmforge.dev
helm repo update

helm install my-postgres helmforge/postgresql -f pg-values.yaml
```

Дождаться, пока под `my-postgres-postgresql-0` станет `Running`:

```bash
kubectl get pods -l app.kubernetes.io/name=postgresql
```

### 4. Собрать Docker-образ приложения и загрузить его в Minikube

```bash
eval $(minikube docker-env)
docker build -t user-service:0.1.0 .
```

> `eval $(minikube docker-env)` действует в текущей сессии терминала. Образ соберётся сразу в хранилище Minikube.

### 5. Установить Helm-чарт приложения

```bash
helm install user-service ./helm/user-service
```

Helm автоматически:
1. Запустит **Job** `user-service-migrate-0-1-0` — применит миграции (`alembic upgrade head`).
2. После успешного завершения Job создаст Deployment, Service, Ingress, ConfigMap.

Проверить, что миграции применились:

```bash
kubectl get jobs
kubectl logs job/user-service-migrate-0-1-0   # если под ещё существует
```

# Порядок манифестов обеспечивается Helm-хуками.
# Эквивалент ручного применения (если бы делали без Helm):
kubectl apply -f helm/user-service/templates/configmap.yaml
kubectl apply -f helm/user-service/templates/migration-job.yaml   # дождаться COMPLETIONS 1/1
kubectl apply -f helm/user-service/templates/deployment.yaml
kubectl apply -f helm/user-service/templates/service.yaml
kubectl apply -f helm/user-service/templates/ingress.yaml

### 6. Настроить доступ с хоста

В отдельном терминале (оставить открытым):

```bash
minikube tunnel
```

В `/etc/hosts` добавить:

```
127.0.0.1 arch.homework
```

Проверить доступность:

```bash
curl -s -o /dev/null -w "%{http_code}\n" http://arch.homework/openapi.json
# ожидается 200
```

## 🧪 Проверка CRUD через Postman/newman

Коллекция: `postman/user-service.postman_collection.json`. Базовый URL — `http://arch.homework`.

```bash
npm install -g newman
newman run postman/user-service.postman_collection.json
```

Ожидаемый результат — все тесты `✓`, `0 failing`. Вывод прогона приложен в `newman-output.txt`.

## 📦 Команда применения миграций

Миграции оформлены как Kubernetes **Job** с Helm-хуком `pre-install,pre-upgrade`. Это значит, что они запускаются **автоматически** при `helm install` / `helm upgrade` — до раскатки новой версии приложения. Если нужно запустить вручную:

```bash
kubectl create job --from=cronjob/... # не применимо, у нас hook-Job
# поэтому для ручного запуска:
helm upgrade user-service ./helm/user-service
```

## 📂 Структура Helm-чарта

```
helm/user-service/
├── Chart.yaml
├── values.yaml
└── templates/
    ├── configmap.yaml        # несекретная конфигурация (DB_HOST, DB_PORT, POSTGRES_DB)
    ├── secret.yaml           # НЕ используется (Secret создаётся вручную через kubectl)
    ├── migration-job.yaml    # Job с hook'ом pre-install/pre-upgrade — alembic upgrade head
    ├── deployment.yaml       # Deployment приложения
    ├── service.yaml          # ClusterIP-сервис
    └── ingress.yaml          # Ingress на arch.homework
```

## 🔐 Секреты

Пароли PostgreSQL хранятся в Secret `postgres-credentials`, который:
- создаётся вручную командой `kubectl create secret ...`;
- используется и чартом БД (через `auth.existingSecret`), и приложением (через `secretKeyRef`).

В репозитории пароль `postgres/postgres` фигурирует только как учебный пример. В реальном проекте — генерируется случайно и не попадает в git.

## 📸 Артефакты

- `newman_test.png` — скриншот успешного прогона коллекции.

## ❓ Troubleshooting

**`curl http://arch.homework` возвращает `000`**
→ Не запущен `minikube tunnel` (на macOS обязателен) или в `/etc/hosts` не указан `127.0.0.1 arch.homework`.

**Job миграций падает с `configmap not found`**
→ В `migration-job.yaml` не должно быть ссылок на ConfigMap — только на Secret и значения из `values.yaml` (см. текущую версию).

**`ErrImageNeverPull` / `ImagePullBackOff`**
→ Образ не загружен в Minikube. Выполните `eval $(minikube docker-env) && docker build -t user-service:0.1.0 .`.

**`ModuleNotFoundError: No module named 'psycopg'`**
→ В `requirements.txt` должен быть `psycopg2-binary`, а `DATABASE_URL` — с явным драйвером: `postgresql+psycopg2://...`.