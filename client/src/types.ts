// Shapes returned by the FastAPI backend (see fastapi_server/models.py and chat.py).

export interface Product {
  id: string;
  productName: string;
  brand: string;
  price: string;
  discountPrice: string;
  imageUrl: string;
  category: string;
  subCategory: string;
  absoluteUrl: string;
}

export interface PaginatedProducts {
  items: Product[];
  page: number;
  pageSize: number;
  total: number;
  hasMore: boolean;
}

export interface IngredientMatch {
  ingredient: string;
  matches: Product[];
}
