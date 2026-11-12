# HackTheRecipe

[![CI](https://github.com/roshanbinoj-iiitk/HackTheRecipe/actions/workflows/ci.yml/badge.svg)](https://github.com/roshanbinoj-iiitk/HackTheRecipe/actions/workflows/ci.yml)

> Portfolio demo: a grocery store where you type a dish and an AI assistant builds the cart. Not a real shop, and not affiliated with BigBasket or Walmart.

## AI-Powered Recipe Assistant

An AI-powered recipe assistant that auto-generates grocery lists from recipe names and adds items to the cart.

### The Problem

Customers often forget essential ingredients while shopping for recipes, leading to frustration and extra trips. While they may plan meals in advance, they either miss listing all items or forget minor ones like spices, condiments, or rarely used ingredients. This results in incomplete shopping and a poor cooking experience. The issue affects all types of customers, especially working individuals and students, and usually occurs during online grocery planning or in-store visits without a proper checklist.

### The Solution

We’re building an AI-based recipe assistant that takes the name of any dish (e.g., “lasagna” or “paneer butter masala”) and automatically extracts the full list of ingredients required using NLP and a recipe database. It cross-checks users’ current pantry items and compiles a complete grocery list, directly integrating it with the cart for quick checkout.

This is a full-stack e-commerce product catalog built with React (frontend) and FastAPI (backend). Features 27000+ grocery products with search, filtering, and shopping cart functionality.

## Features

- 💬 **Chat**: AI-powered recipe assistant for grocery list generation
- 🛒 **Shopping Cart**: Add/remove items and adjust quantities. The cart is saved in your browser (`localStorage`), so each browser has its own cart and it survives reloads
- 🔍 **Search**: Real-time product search by name, brand, or category
- 🏷️ **Filtering**: Category-based filtering and price sorting
- 📱 **Responsive**: Mobile-first design with Tailwind CSS
- 🎨 **Theme**: Blue/yellow brand colours defined as CSS variables
- 💾 **Data Persistence**: Cart in `localStorage`; product catalogue in SQLite

## Tech Stack

- **Frontend**: React 18, TypeScript, Vite, Tailwind CSS
- **Backend**: FastAPI (Python 3.12)
- **UI Components**: Shadcn/ui (Radix UI primitives)
- **State Management**: TanStack Query, React hooks
- **Styling**: Tailwind CSS with a small custom brand theme

## Quick Start

### Prerequisites

- Node.js **20.11+** (Vite config uses `import.meta.dirname`)
- Python **3.12** (the tested version)

### Frontend (React)

Run these from the **repo root** (that is where `package.json` lives):

```bash
npm install
npm run dev
```

The frontend is served at `http://localhost:5173`. Copy `.env.example` to `.env` if your backend is not on `http://localhost:8000`.

### Backend (FastAPI)

From the repo root:

```bash
python -m venv fastapi_server/venv
```

```bash
fastapi_server/venv/bin/pip install -r fastapi_server/requirements.txt
```

```bash
cp fastapi_server/.env.example fastapi_server/.env   # then fill in GEMINI_API_KEY etc.
```

```bash
cd fastapi_server && venv/bin/uvicorn main:app --reload --port 8000
```

To start it from the repo root instead, pass `--app-dir fastapi_server` (the modules use flat imports):

```bash
fastapi_server/venv/bin/uvicorn main:app --app-dir fastapi_server --reload --port 8000
```

The API is served at `http://localhost:8000`. On Windows use `fastapi_server\venv\Scripts\` instead of `fastapi_server/venv/bin/`.

**Reseeding the catalogue:** the CSV is only loaded into an empty table. Delete `$DB_DIR/products.db` (default `/tmp/fastapi/products.db`) and restart to reload it. The server refuses to start if the CSV is missing or yields no products.

### Tests

```bash
fastapi_server/venv/bin/pip install -r fastapi_server/requirements-dev.txt
cd fastapi_server && venv/bin/python -m pytest -q
```

Tests use fakes for Gemini and Redis, so they need no API keys or network.

Type-check the backend with `cd fastapi_server && venv/bin/mypy` (configured in `fastapi_server/mypy.ini`).

### Continuous integration

`.github/workflows/ci.yml` runs on every push and pull request:

- **frontend**: `npm ci`, `npm run check` (TypeScript), `npm run build`
- **backend**: `pip install -r requirements-dev.txt`, `mypy`, `pytest -q`

The backend job uses the fake LLM chain and `fakeredis`, so the workflow needs no secrets.

## Project Structure

```
├── client/                 # React frontend
│   ├── src/
│   │   ├── components/     # UI components
│   │   ├── hooks/          # Custom React hooks
│   │   ├── pages/          # Page components
│   │   └── lib/            # Utilities
├── fastapi_server/         # FastAPI backend (Python)
│   ├── main.py             # API entry point
│   ├── chat.py             # Ingredient extraction and product matching
│   ├── models.py           # Data models
│   ├── storage.py          # Data management
│   ├── products.db         # (optional) SQLite DB
│   └── bigbasket_products.csv # Product data
└── attached_assets/        # Product data (CSV)
```

## Available Scripts

- `npm run dev` - Start development server
- `npm run build` - Build for production
- `npm run start` - Start production server

## Customization

### Adding Your Own Products

1. Place your product CSV file in the `attached_assets/` directory.
2. Make sure your CSV columns are: ProductID, ProductName, Brand, Price, DiscountPrice, Image_Url, Category, SubCategory, Absolute_Url.
3. Update the filename in the backend config or replace `bigbasket_products.csv` with your file.
4. Delete `$DB_DIR/products.db` and restart the backend server to load the new product data.

### Theming

Edit `client/src/index.css` to customize colors:

```css
:root {
  --brand-blue: hsl(207, 100%, 40%);
  --brand-yellow: hsl(48, 100%, 56%);
  --brand-dark-blue: hsl(207, 100%, 28%);
}
```

## API Endpoints

- `GET /api/products` — Paginated products. Query params: `page`, `page_size`, `q`, `category`, `sort`.
- `GET /api/products/search?q={query}` — Paginated search results. Query params: `page`, `page_size`, `sort`.
- `GET /api/products/category/{category}` — Paginated category results. Query params: `page`, `page_size`, `sort`.
- `GET /api/products/categories` — Distinct product categories.
- `POST /api/chat` — Sends a dish name to the AI assistant and returns its ingredients, each with matching products.

The cart has no API: it is stored in the browser.

### Ingredient cache

- Ingredient lists from Gemini are cached in Redis under `ingredients:v2:<message>` as JSON validated against the `IngredientResult` schema, and re-validated on every read (invalid entries are deleted and refetched). Non-food answers are cached too.
- Reads use a single `GETEX` round trip, which also refreshes the TTL (needs Redis 6.2+). The TTL is `INGREDIENT_CACHE_TTL` seconds, defaulting to 7 days (604800) when unset or above 30 days.
- The Redis connection is opened at startup so the first user request does not pay for it.
- Put Redis in the same region as the backend. Every cache read, cache write and rate-limit check is a network round trip; `docs/benchmarks/cache.txt` shows what that costs with a distant Redis.
- Product matching runs on every request, cached or not, so the cache shortens the ingredient-extraction step, not the whole request.
- Benchmark: `cd fastapi_server && venv/bin/python scripts/bench_cache.py --out ../docs/benchmarks/cache.txt` (real Gemini and Redis; use `--redis fake --llm fake` for a no-network smoke test).

### Ranking benchmark

`fastapi_server/tests/ranking_benchmark.json` holds 50 ingredient queries (staples, Indian spice names, known hard cases and rarer items), each with the product IDs that count as a correct purchase and the rule used to label them. The labels are derived from the rules in `scripts/label_ranking.py`.

```bash
cd fastapi_server
venv/bin/python scripts/eval_ranking.py                  # top-1, top-3, MRR@8 and the misses
venv/bin/python scripts/eval_ranking.py --label NAME     # also save tests/ranking_results_NAME.txt
```

Matching uses an inverted token index built when the catalogue loads: only products that share a whole name/brand token, or a name-token prefix, with the ingredient are scored, so words that merely contain the ingredient (for example "raw" inside "strawberry") are never candidates. Timing: `venv/bin/python scripts/bench_matching.py` (results in `docs/benchmarks/matching_before.txt` and `matching_after.txt`).

`pytest` fails if top-3 accuracy drops below the last recorded value (`min_top3_accuracy`). One query (star anise) has no matching product in the catalogue and is kept so the query list stays as originally fixed.

### Chat limits

- Messages are trimmed and must be 1–200 characters; anything else gets `422` before the model is called.
- `POST /api/chat` is rate-limited per client IP to `CHAT_RATE_LIMIT` requests per minute (default 10), using a fixed one-minute window in Redis. Over the limit the API returns `429` with a `Retry-After` header.
- The limit only applies while Redis is reachable. If Redis is down or not configured the limiter fails open (requests are allowed and a warning is logged), so a cache outage does not take the chat down.
- Behind a proxy such as Vercel, set `TRUST_PROXY=1` so the client IP is read from `X-Forwarded-For`. Leave it off otherwise, or clients could spoof that header.
- Non-food requests return `400`; a failed or malformed model response returns `502`.

## Deployment

### Local Production

```bash
npm run build
npm run start
```
The app will be available at `http://localhost:5173` (frontend) and `http://localhost:8000` (backend).

### Cloud Deployment

You can deploy this project on:

- Vercel (frontend)
- Netlify (frontend)
- Railway (fullstack)
- Heroku (backend)
- Any Node.js or Python hosting platform

**Backend:**  
Deploy the FastAPI server using Uvicorn or Gunicorn.  
Set your environment variables (e.g., `GEMINI_API_KEY`) in your cloud provider.

**Frontend:**  
Deploy the React app using Vercel, Netlify, or similar platforms.  
Set `NODE_ENV=production` for production builds.

Refer to your cloud provider's documentation for

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Test thoroughly
5. Submit a pull request

## Data and attribution

Product data comes from the public **BigBasket product dataset** (`fastapi_server/bigbasket_products.csv`, 27,554 products after dropping one row with a blank name). Product images are not served by this app; cards show a placeholder when a remote image is unavailable.

> **Licence check pending:** the dataset's licence and any attribution it requires still need to be confirmed on its source page and recorded here.

## License

The source code is MIT licensed. The product dataset is third-party data and is covered by its own licence (see above).

## Support

For issues or questions, please create an issue in the repository or contact the maintainer.
