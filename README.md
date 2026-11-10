# Walmart Product Catalog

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
- 🎨 **Walmart Theme**: Blue/yellow branding with modern UI
- 💾 **Data Persistence**: Cart in `localStorage`; product catalogue in SQLite

## Tech Stack

- **Frontend**: React 18, TypeScript, Vite, Tailwind CSS
- **Backend**: FastAPI (Python 3.12)
- **UI Components**: Shadcn/ui (Radix UI primitives)
- **State Management**: TanStack Query, React hooks
- **Styling**: Tailwind CSS with custom Walmart theme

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
  --walmart-blue: hsl(207, 100%, 40%);
  --walmart-yellow: hsl(48, 100%, 56%);
  --walmart-dark-blue: hsl(207, 100%, 28%);
}
```

## API Endpoints

- `GET /api/products` — Paginated products. Query params: `page`, `page_size`, `q`, `category`, `sort`.
- `GET /api/products/search?q={query}` — Paginated search results. Query params: `page`, `page_size`, `sort`.
- `GET /api/products/category/{category}` — Paginated category results. Query params: `page`, `page_size`, `sort`.
- `GET /api/products/categories` — Distinct product categories.
- `POST /api/chat` — Sends a dish name to the AI assistant and returns its ingredients, each with matching products.

The cart has no API: it is stored in the browser.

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

## License

MIT License - feel free to use this project for personal or commercial purposes.

## Support

For issues or questions, please create an issue in the repository or contact the maintainer.# HackTheRecipe
