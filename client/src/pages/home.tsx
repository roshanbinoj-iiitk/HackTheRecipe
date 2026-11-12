import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { keepPreviousData, useQuery } from "@tanstack/react-query";
import Header from "@/components/header";
import ProductCard from "@/components/product-card";
import CartSidebar from "@/components/cart-sidebar";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import {
  Sheet,
  SheetContent,
  SheetDescription,
  SheetHeader,
  SheetTitle,
} from "@/components/ui/sheet";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import {
  Pagination,
  PaginationContent,
  PaginationEllipsis,
  PaginationItem,
  PaginationLink,
  PaginationNext,
  PaginationPrevious,
} from "@/components/ui/pagination";
import { Skeleton } from "@/components/ui/skeleton";
import { Search } from "lucide-react";
import { useCart } from "@/hooks/use-cart";
import { useIsMobile } from "@/hooks/use-mobile";
import { useToast } from "@/hooks/use-toast";
import type { PaginatedProducts } from "@/types";

const DEMO_STORAGE_KEY = "htr_demo_seen";
const DEMO_CHAT_MESSAGE = "paneer butter masala";

type SpotlightRect = {
  top: number;
  left: number;
  width: number;
  height: number;
};

export default function Home() {
  const [searchQuery, setSearchQuery] = useState("");
  const [selectedCategory, setSelectedCategory] = useState("");
  const [sortOption, setSortOption] = useState("name");
  const [currentPage, setCurrentPage] = useState(1);
  const [isCartOpen, setIsCartOpen] = useState(false);
  const [isChatOpen, setIsChatOpen] = useState(false);
  const [isDemoOpen, setIsDemoOpen] = useState(false);
  const [demoStep, setDemoStep] = useState(0);
  const [hasSeenDemo, setHasSeenDemo] = useState(false);
  const [spotlightRect, setSpotlightRect] = useState<SpotlightRect | null>(
    null
  );
  const productsPerPage = 50;
  const isMobile = useIsMobile();
  const { toast } = useToast();
  const searchInputRef = useRef<HTMLInputElement | null>(null);
  const chatButtonRef = useRef<HTMLButtonElement | null>(null);
  const cartButtonRef = useRef<HTMLButtonElement | null>(null);
  const filtersRef = useRef<HTMLDivElement | null>(null);

  const {
    cartItems,
    addToCart,
    removeFromCart,
    changeQuantity,
    clearCart,
    getCartTotal,
    getCartCount,
  } = useCart();

  const productQueryParams = useMemo(() => {
    const params = new URLSearchParams();
    params.set("page", String(currentPage));
    params.set("page_size", String(productsPerPage));
    if (searchQuery) {
      params.set("q", searchQuery);
    }
    if (selectedCategory) {
      params.set("category", selectedCategory);
    }
    if (sortOption) {
      params.set("sort", sortOption);
    }
    return params.toString();
  }, [currentPage, productsPerPage, searchQuery, selectedCategory, sortOption]);

  const productsUrl = `/api/products?${productQueryParams}`;

  const {
    data: productsData,
    isLoading,
    isFetching,
    error,
  } = useQuery<PaginatedProducts>({
    queryKey: [productsUrl],
    placeholderData: keepPreviousData,
  });

  const { data: categories = [] } = useQuery<string[]>({
    queryKey: ["/api/products/categories"],
  });

  const products = productsData?.items ?? [];
  const totalProducts = productsData?.total ?? 0;
  const totalPages = Math.max(1, Math.ceil(totalProducts / productsPerPage));

  const pageNumbers = useMemo(() => {
    const pages: number[] = [];
    const start = Math.max(1, currentPage - 2);
    const end = Math.min(totalPages, currentPage + 2);
    for (let i = start; i <= end; i += 1) {
      pages.push(i);
    }
    return pages;
  }, [currentPage, totalPages]);

  const handleSearch = (query: string) => {
    setSearchQuery(query);
    setCurrentPage(1);
  };

  const handleCategoryChange = (category: string) => {
    setSelectedCategory(category === "all" ? "" : category);
    setCurrentPage(1);
  };

  const handleSortChange = (sort: string) => {
    setSortOption(sort);
    setCurrentPage(1);
  };

  const handlePageChange = (page: number) => {
    if (page !== currentPage) {
      setCurrentPage(page);
    }
  };

  const demoSteps = [
    {
      title: "Welcome to HackTheRecipe",
      description:
        "Here is a quick tour of the store. We will show search, filters, the AI chat, and your cart.",
    },
    {
      title: "Search products",
      description:
        "We will search for a popular item so you can see how results update in real time.",
    },
    {
      title: "Filter and sort",
      description:
        "Apply a category filter and sort by price to find the best deals faster.",
    },
    {
      title: "Ask Recipe Master",
      description:
        `Click Recipe Master to open chat, then we will ask for ${DEMO_CHAT_MESSAGE}.`,
    },
    {
      title: "Review your cart",
      description:
        "Open the cart sidebar to review items, adjust quantities, and check out.",
    },
  ];

  const totalDemoSteps = demoSteps.length;
  const currentDemoStep = demoSteps[Math.min(demoStep, totalDemoSteps - 1)];
  const isLastDemoStep = demoStep >= totalDemoSteps - 1;
  const demoChatMessage =
    isDemoOpen && demoStep === 3 ? DEMO_CHAT_MESSAGE : undefined;
  const demoChatAutoSend = isDemoOpen && demoStep === 3;
  const demoChatAutoAddFirst = isDemoOpen && demoStep === 3;

  const markDemoSeen = () => {
    try {
      localStorage.setItem(DEMO_STORAGE_KEY, "true");
    } catch {
      // Ignore storage write errors (private mode, blocked storage).
    }
    setHasSeenDemo(true);
  };

  const handleDemoFinish = () => {
    markDemoSeen();
    setIsDemoOpen(false);
    setIsChatOpen(false);
    toast({
      title: "Demo complete",
      description: "You are ready to shop and cook.",
    });
  };

  const handleDemoSkip = () => {
    markDemoSeen();
    setIsDemoOpen(false);
    setIsChatOpen(false);
    setIsCartOpen(false);
  };

  const handleDemoNext = () => {
    if (isLastDemoStep) {
      handleDemoFinish();
      return;
    }
    setDemoStep((prev) => Math.min(prev + 1, totalDemoSteps - 1));
  };

  const handleDemoBack = () => {
    setDemoStep((prev) => Math.max(prev - 1, 0));
  };

  const handleReplayDemo = () => {
    setDemoStep(0);
    setIsChatOpen(false);
    setIsCartOpen(false);
    setIsDemoOpen(true);
  };

  const handleDemoOpenChange = (open: boolean) => {
    if (!open) {
      handleDemoSkip();
      return;
    }
    setIsDemoOpen(true);
  };

  const updateSpotlight = useCallback(() => {
    if (!isDemoOpen) {
      setSpotlightRect(null);
      return;
    }

    let target: HTMLElement | null = null;

    if (demoStep <= 1) {
      target = searchInputRef.current;
    } else if (demoStep === 2) {
      target = filtersRef.current;
    } else if (demoStep === 3) {
      target = chatButtonRef.current;
    } else if (demoStep === 4) {
      target = cartButtonRef.current;
    }

    if (!target) {
      setSpotlightRect(null);
      return;
    }

    const rect = target.getBoundingClientRect();
    const padding = demoStep === 2 ? 12 : 10;

    setSpotlightRect({
      top: rect.top - padding,
      left: rect.left - padding,
      width: rect.width + padding * 2,
      height: rect.height + padding * 2,
    });
  }, [demoStep, isDemoOpen]);

  useEffect(() => {
    try {
      const seen = localStorage.getItem(DEMO_STORAGE_KEY) === "true";
      setHasSeenDemo(seen);
      if (!seen) {
        setDemoStep(0);
        setIsDemoOpen(true);
      }
    } catch {
      setHasSeenDemo(false);
      setDemoStep(0);
      setIsDemoOpen(true);
    }
  }, []);

  useEffect(() => {
    if (!isDemoOpen) {
      return;
    }

    if (demoStep === 0) {
      setIsChatOpen(false);
      setIsCartOpen(false);
    }

    if (demoStep === 1) {
      handleSearch("tomato");
    }

    if (demoStep === 2) {
      handleSortChange("price-low");
      if (!selectedCategory && categories.length > 0) {
        handleCategoryChange(categories[7]);
      }
    }

    if (demoStep === 3) {
      setIsChatOpen(false);
      setIsCartOpen(false);
    }

    if (demoStep === 4) {
      setIsCartOpen(true);
      setIsChatOpen(false);
    }
  }, [demoStep, isDemoOpen, categories, selectedCategory]);

  useEffect(() => {
    updateSpotlight();
  }, [updateSpotlight]);

  useEffect(() => {
    if (!isDemoOpen) {
      return;
    }

    const handleUpdate = () => updateSpotlight();

    window.addEventListener("resize", handleUpdate);
    window.addEventListener("scroll", handleUpdate, true);

    return () => {
      window.removeEventListener("resize", handleUpdate);
      window.removeEventListener("scroll", handleUpdate, true);
    };
  }, [isDemoOpen, updateSpotlight]);

  if (error) {
    return (
      <div className="min-h-screen flex items-center justify-center">
        <div className="text-center">
          <h2 className="text-xl font-semibold text-gray-900 mb-2">
            Error loading products
          </h2>
          <p className="text-gray-600">Please try again later</p>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-gray-50">
      <Header
        onSearch={handleSearch}
        searchQuery={searchQuery}
        cartCount={getCartCount()}
        onCartClick={() => setIsCartOpen(true)}
        addToCart={addToCart}
        isChatOpen={isChatOpen}
        onChatOpenChange={setIsChatOpen}
        onReplayDemo={hasSeenDemo ? handleReplayDemo : undefined}
        searchInputRef={searchInputRef}
        chatButtonRef={chatButtonRef}
        cartButtonRef={cartButtonRef}
        demoChatMessage={demoChatMessage}
        demoChatAutoSend={demoChatAutoSend}
        demoChatAutoAddFirst={demoChatAutoAddFirst}
      />

      <main className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-6">
        {/* Stats and Filters Bar */}
        <div className="flex flex-col sm:flex-row justify-between items-start sm:items-center mb-6">
          <div className="mb-4 sm:mb-0">
            <h1 className="text-2xl font-bold text-gray-900">
              Fresh Groceries & Daily Essentials
            </h1>
            <p className="text-gray-600 mt-1">
              {isLoading || isFetching
                ? "Loading products..."
                : totalProducts === 0
                ? "No products found"
                : `Showing ${products.length} of ${totalProducts} products`}
            </p>
          </div>

          <div className="flex w-full sm:w-auto items-center gap-2 sm:gap-4" ref={filtersRef}>
            <Select
              value={selectedCategory || "all"}
              onValueChange={handleCategoryChange}
            >
              <SelectTrigger className="min-w-0 flex-1 sm:flex-none sm:w-48">
                <SelectValue placeholder="All Categories" />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="all">All Categories</SelectItem>
                {categories.map((category) => (
                  <SelectItem key={category} value={category}>
                    {category}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>

            <Select value={sortOption} onValueChange={handleSortChange}>
              <SelectTrigger className="min-w-0 flex-1 sm:flex-none sm:w-48">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="name">Sort by Name</SelectItem>
                <SelectItem value="price-low">Price: Low to High</SelectItem>
                <SelectItem value="price-high">Price: High to Low</SelectItem>
                <SelectItem value="discount">Best Discount</SelectItem>
              </SelectContent>
            </Select>
          </div>
        </div>

        {/* Loading State */}
        {isLoading && (
          <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 lg:grid-cols-4 xl:grid-cols-5 gap-6">
            {Array.from({ length: 20 }).map((_, i) => (
              <div key={i} className="bg-white rounded-lg p-4">
                <Skeleton className="w-full h-48 mb-4" />
                <Skeleton className="h-4 w-3/4 mb-2" />
                <Skeleton className="h-4 w-1/2 mb-4" />
                <Skeleton className="h-8 w-full" />
              </div>
            ))}
          </div>
        )}

        {/* No Results State */}
        {!isLoading && totalProducts === 0 && (
          <div className="text-center py-12">
            <Search className="mx-auto h-12 w-12 text-gray-400 mb-4" />
            <h3 className="text-xl font-semibold text-gray-900 mb-2">
              No products found
            </h3>
            <p className="text-gray-600">
              Try adjusting your search or filters
            </p>
          </div>
        )}

        {/* Product Grid */}
        {!isLoading && products.length > 0 && (
          <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 lg:grid-cols-4 xl:grid-cols-5 gap-6">
            {products.map((product) => (
              <ProductCard
                key={product.id}
                product={product}
                onAddToCart={addToCart}
              />
            ))}
          </div>
        )}

        {!isLoading && totalProducts > 0 && totalPages > 1 && (
          <Pagination className="mt-8">
            <PaginationContent className="flex-wrap justify-center">
              <PaginationItem>
                <PaginationPrevious
                  href="#"
                  onClick={(event) => {
                    event.preventDefault();
                    if (currentPage > 1) {
                      handlePageChange(currentPage - 1);
                    }
                  }}
                  className={
                    currentPage === 1 ? "pointer-events-none opacity-50" : ""
                  }
                />
              </PaginationItem>

              {pageNumbers[0] > 1 && (
                <PaginationItem>
                  <PaginationLink
                    href="#"
                    onClick={(event) => {
                      event.preventDefault();
                      handlePageChange(1);
                    }}
                  >
                    1
                  </PaginationLink>
                </PaginationItem>
              )}

              {pageNumbers[0] > 2 && (
                <PaginationItem>
                  <PaginationEllipsis />
                </PaginationItem>
              )}

              {pageNumbers.map((page) => (
                <PaginationItem key={page}>
                  <PaginationLink
                    href="#"
                    isActive={page === currentPage}
                    onClick={(event) => {
                      event.preventDefault();
                      handlePageChange(page);
                    }}
                  >
                    {page}
                  </PaginationLink>
                </PaginationItem>
              ))}

              {pageNumbers[pageNumbers.length - 1] < totalPages - 1 && (
                <PaginationItem>
                  <PaginationEllipsis />
                </PaginationItem>
              )}

              {pageNumbers[pageNumbers.length - 1] < totalPages && (
                <PaginationItem>
                  <PaginationLink
                    href="#"
                    onClick={(event) => {
                      event.preventDefault();
                      handlePageChange(totalPages);
                    }}
                  >
                    {totalPages}
                  </PaginationLink>
                </PaginationItem>
              )}

              <PaginationItem>
                <PaginationNext
                  href="#"
                  onClick={(event) => {
                    event.preventDefault();
                    if (currentPage < totalPages) {
                      handlePageChange(currentPage + 1);
                    }
                  }}
                  className={
                    currentPage === totalPages
                      ? "pointer-events-none opacity-50"
                      : ""
                  }
                />
              </PaginationItem>
            </PaginationContent>
          </Pagination>
        )}
      </main>

      {/* Footer */}
      <footer className="bg-white border-t border-gray-200 mt-12">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
          <div className="grid grid-cols-1 md:grid-cols-4 gap-8">
            <div>
              <h3 className="text-lg font-semibold text-gray-900 mb-4">
                HackTheRecipe
              </h3>
              <p className="text-gray-600 text-sm">
                Tell Recipe Master what you want to cook and build the whole
                grocery cart in one conversation.
              </p>
            </div>
            <div>
              <h4 className="font-medium text-gray-900 mb-3">Quick Links</h4>
              <ul className="space-y-2 text-sm text-gray-600">
                <li>
                  <a
                    href="#"
                    className="hover:text-brand-blue transition-colors"
                  >
                    About Us
                  </a>
                </li>
                <li>
                  <a
                    href="#"
                    className="hover:text-brand-blue transition-colors"
                  >
                    Contact
                  </a>
                </li>
                <li>
                  <a
                    href="#"
                    className="hover:text-brand-blue transition-colors"
                  >
                    Terms of Service
                  </a>
                </li>
              </ul>
            </div>
            <div>
              <h4 className="font-medium text-gray-900 mb-3">Categories</h4>
              <ul className="space-y-2 text-sm text-gray-600">
                <li>
                  <a
                    href="#"
                    className="hover:text-brand-blue transition-colors"
                  >
                    Fruits & Vegetables
                  </a>
                </li>
                <li>
                  <a
                    href="#"
                    className="hover:text-brand-blue transition-colors"
                  >
                    Dairy & Eggs
                  </a>
                </li>
                <li>
                  <a
                    href="#"
                    className="hover:text-brand-blue transition-colors"
                  >
                    Snacks & Beverages
                  </a>
                </li>
              </ul>
            </div>
            <div>
              <h4 className="font-medium text-gray-900 mb-3">Connect</h4>
              <div className="flex space-x-3">
                <a
                  href="#"
                  className="text-gray-400 hover:text-brand-blue transition-colors"
                >
                  <span className="sr-only">Facebook</span>
                  <svg
                    className="w-5 h-5"
                    fill="currentColor"
                    viewBox="0 0 20 20"
                  >
                    <path
                      fillRule="evenodd"
                      d="M20 10C20 4.477 15.523 0 10 0S0 4.477 0 10c0 4.991 3.657 9.128 8.438 9.878v-6.987h-2.54V10h2.54V7.797c0-2.506 1.492-3.89 3.777-3.89 1.094 0 2.238.195 2.238.195v2.46h-1.26c-1.243 0-1.63.771-1.63 1.562V10h2.773l-.443 2.89h-2.33v6.988C16.343 19.128 20 14.991 20 10z"
                      clipRule="evenodd"
                    />
                  </svg>
                </a>
                <a
                  href="#"
                  className="text-gray-400 hover:text-brand-blue transition-colors"
                >
                  <span className="sr-only">Twitter</span>
                  <svg
                    className="w-5 h-5"
                    fill="currentColor"
                    viewBox="0 0 20 20"
                  >
                    <path d="M6.29 18.251c7.547 0 11.675-6.253 11.675-11.675 0-.178 0-.355-.012-.53A8.348 8.348 0 0020 3.92a8.19 8.19 0 01-2.357.646 4.118 4.118 0 001.804-2.27 8.224 8.224 0 01-2.605.996 4.107 4.107 0 00-6.993 3.743 11.65 11.65 0 01-8.457-4.287 4.106 4.106 0 001.27 5.477A4.073 4.073 0 01.8 7.713v.052a4.105 4.105 0 003.292 4.022 4.095 4.095 0 01-1.853.07 4.108 4.108 0 003.834 2.85A8.233 8.233 0 010 16.407a11.616 11.616 0 006.29 1.84" />
                  </svg>
                </a>
                <a
                  href="#"
                  className="text-gray-400 hover:text-brand-blue transition-colors"
                >
                  <span className="sr-only">Instagram</span>
                  <svg
                    className="w-5 h-5"
                    fill="currentColor"
                    viewBox="0 0 20 20"
                  >
                    <path
                      fillRule="evenodd"
                      d="M10 0C4.477 0 0 4.484 0 10.017c0 4.425 2.865 8.18 6.839 9.504.5.092.682-.217.682-.483 0-.237-.008-.868-.013-1.703-2.782.605-3.369-1.343-3.369-1.343-.454-1.158-1.11-1.466-1.11-1.466-.908-.62.069-.608.069-.608 1.003.07 1.531 1.032 1.531 1.032.892 1.53 2.341 1.088 2.91.832.092-.647.35-1.088.636-1.338-2.22-.253-4.555-1.113-4.555-4.951 0-1.093.39-1.988 1.029-2.688-.103-.253-.446-1.272.098-2.65 0 0 .84-.27 2.75 1.026A9.564 9.564 0 0110 4.844c.85.004 1.705.115 2.504.337 1.909-1.296 2.747-1.027 2.747-1.027.546 1.379.203 2.398.1 2.651.64.7 1.028 1.595 1.028 2.688 0 3.848-2.339 4.695-4.566 4.942.359.31.678.921.678 1.856 0 1.338-.012 2.419-.012 2.747 0 .268.18.58.688.482A10.019 10.019 0 0020 10.017C20 4.484 15.522 0 10 0z"
                      clipRule="evenodd"
                    />
                  </svg>
                </a>
              </div>
            </div>
          </div>
          <div className="border-t border-gray-200 mt-8 pt-6 text-center text-sm text-gray-600">
            <p>
              &copy; 2026 HackTheRecipe · Portfolio demo. Product data from the
              public BigBasket dataset; not affiliated with BigBasket or
              Walmart.
            </p>
          </div>
        </div>
      </footer>

      {/* Cart Sidebar */}
      <CartSidebar
        isOpen={isCartOpen}
        onClose={() => setIsCartOpen(false)}
        cartItems={cartItems}
        onChangeQuantity={changeQuantity}
        onRemoveItem={removeFromCart}
        onClearCart={clearCart}
        cartTotal={getCartTotal()}
      />

      {isDemoOpen && spotlightRect && (
        <div className="pointer-events-none fixed inset-0 z-40">
          <div
            className="absolute rounded-xl border-2 border-brand-yellow/80 transition-all duration-200"
            style={{
              top: spotlightRect.top,
              left: spotlightRect.left,
              width: spotlightRect.width,
              height: spotlightRect.height,
              boxShadow: "0 0 0 9999px rgba(15, 23, 42, 0.55)",
              backgroundColor: "rgba(255, 255, 255, 0.02)",
            }}
          />
        </div>
      )}

      {/* Demo Overlay */}
      {isMobile ? (
        <Sheet open={isDemoOpen} onOpenChange={handleDemoOpenChange} modal={false}>
          <SheetContent
            side="bottom"
            overlayClassName="bg-transparent pointer-events-none"
            onInteractOutside={(event) => event.preventDefault()}
          >
            <SheetHeader>
              <div className="text-xs uppercase tracking-wide text-gray-500">
                Step {demoStep + 1} of {totalDemoSteps}
              </div>
              <SheetTitle>{currentDemoStep.title}</SheetTitle>
              <SheetDescription>{currentDemoStep.description}</SheetDescription>
            </SheetHeader>
            <div className="flex items-center justify-between gap-2 pt-4">
              <Button variant="ghost" onClick={handleDemoSkip}>
                Skip
              </Button>
              <div className="flex items-center gap-2">
                {demoStep > 0 && (
                  <Button variant="outline" onClick={handleDemoBack}>
                    Back
                  </Button>
                )}
                <Button onClick={handleDemoNext}>
                  {isLastDemoStep ? "Finish" : "Next"}
                </Button>
              </div>
            </div>
          </SheetContent>
        </Sheet>
      ) : (
        <Dialog open={isDemoOpen} onOpenChange={handleDemoOpenChange} modal={false}>
          <DialogContent
            overlayClassName="bg-transparent pointer-events-none"
            className={isChatOpen ? "md:translate-x-[-70%]" : undefined}
            onInteractOutside={(event) => event.preventDefault()}
          >
            <DialogHeader>
              <div className="text-xs uppercase tracking-wide text-gray-500">
                Step {demoStep + 1} of {totalDemoSteps}
              </div>
              <DialogTitle>{currentDemoStep.title}</DialogTitle>
              <DialogDescription>{currentDemoStep.description}</DialogDescription>
            </DialogHeader>
            <div className="flex items-center justify-between gap-2">
              <Button variant="ghost" onClick={handleDemoSkip}>
                Skip
              </Button>
              <div className="flex items-center gap-2">
                {demoStep > 0 && (
                  <Button variant="outline" onClick={handleDemoBack}>
                    Back
                  </Button>
                )}
                <Button onClick={handleDemoNext}>
                  {isLastDemoStep ? "Finish" : "Next"}
                </Button>
              </div>
            </div>
          </DialogContent>
        </Dialog>
      )}
    </div>
  );
}
