# 📜 Precatório Tracker

Aplicação **full-stack** para rastreamento e gestão de **precatórios**, integrando-se às principais APIs do judiciário brasileiro para coletar, organizar e monitorar processos de forma automatizada.

## ✨ Funcionalidades

- 🔎 Rastreamento de precatórios e movimentações processuais.
- 🔗 Integração com APIs do judiciário brasileiro: **DataJud**, **PJe** e **ComunicaAPI / DJEN**.
- 📄 Extração e leitura de documentos PDF (PyMuPDF).
- 🕸️ Coleta de dados de fontes públicas via scraping (BeautifulSoup + HTTPX).
- 🔐 Autenticação de usuários com JWT e senhas protegidas (bcrypt).
- ⚡ Backend assíncrono de alta performance (async SQLAlchemy + asyncpg).
- 🖥️ Interface web para acompanhamento dos processos.

## 🛠️ Tecnologias

| Camada | Tecnologias |
|--------|-------------|
| API | FastAPI, Uvicorn |
| Banco de dados | PostgreSQL (asyncpg), SQLAlchemy (async), Alembic |
| Validação | Pydantic |
| Autenticação | JWT (python-jose), Passlib/bcrypt |
| Integrações | HTTPX, BeautifulSoup4 |
| Documentos | PyMuPDF |
| Frontend | JavaScript |
| Infra | Docker, Docker Compose, Nginx |

## 🏗️ Estrutura

```
.
├── app/        # API e regras de negócio (FastAPI)
├── frontend/   # Interface web
├── nginx/      # Configuração de proxy reverso
├── tests/      # Testes automatizados
├── alembic/    # Migrações de banco de dados
└── docker-compose.yml
```

## 🚀 Como executar

Pré-requisitos: Docker e Docker Compose.

```bash
git clone https://github.com/phfdias88/precatorio-tracker.git
cd precatorio-tracker

cp .env.example .env   # configure suas variáveis de ambiente

docker-compose up --build
```

A API ficará disponível em `http://localhost:8000` e a documentação interativa em `http://localhost:8000/docs`.

## 📌 Status

Projeto em desenvolvimento — integrações com APIs do judiciário em evolução.

## 👤 Autor

**Paulo Henrique Ferreira Dias** — [LinkedIn](https://www.linkedin.com/in/phdias-ti)
