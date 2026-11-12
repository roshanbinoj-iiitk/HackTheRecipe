import { useEffect, useState, type Ref } from "react";
import { Search, User, ShoppingCart, ChefHat, Sparkles } from "lucide-react";
import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";
import ChatWindow from "@/components/chat/ChatWindow";
import type { Product } from "@/types";

interface HeaderProps {
  onSearch: (query: string) => void;
  searchQuery: string;
  cartCount: number;
  onCartClick: () => void;
  addToCart: (product: Product, quantity?: number) => void;
  isChatOpen?: boolean;
  onChatOpenChange?: (open: boolean) => void;
  onReplayDemo?: () => void;
  searchInputRef?: Ref<HTMLInputElement>;
  chatButtonRef?: Ref<HTMLButtonElement>;
  cartButtonRef?: Ref<HTMLButtonElement>;
  demoChatMessage?: string;
  demoChatAutoSend?: boolean;
  demoChatAutoAddFirst?: boolean;
}

export default function Header({
  onSearch,
  searchQuery,
  cartCount,
  onCartClick,
  addToCart,
  isChatOpen: isChatOpenProp,
  onChatOpenChange,
  onReplayDemo,
  searchInputRef,
  chatButtonRef,
  cartButtonRef,
  demoChatMessage,
  demoChatAutoSend,
  demoChatAutoAddFirst,
}: HeaderProps) {
  const [localSearchQuery, setLocalSearchQuery] = useState(searchQuery);
  const [isChatOpenInternal, setIsChatOpenInternal] = useState(false);
  const isChatOpen = isChatOpenProp ?? isChatOpenInternal;
  const setChatOpen = (open: boolean) => {
    if (onChatOpenChange) {
      onChatOpenChange(open);
      return;
    }
    setIsChatOpenInternal(open);
  };

  useEffect(() => {
    setLocalSearchQuery(searchQuery);
  }, [searchQuery]);

  const handleSearch = (e: React.FormEvent) => {
    e.preventDefault();
    onSearch(localSearchQuery);
  };

  const handleInputChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const value = e.target.value;
    setLocalSearchQuery(value);
    onSearch(value);
  };

  const toggleChat = () => setChatOpen(!isChatOpen);
  const closeChat = () => setChatOpen(false);

  return (
    <>
      <header className="bg-white shadow-sm border-b border-gray-200 sticky top-0 z-50">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="flex flex-wrap items-center justify-between gap-2 py-2 lg:h-16 lg:py-0">
            {/* Logo */}
            <div className="flex items-center">
              <div className="text-xl sm:text-2xl font-bold text-brand-blue">
                <ShoppingCart className="inline mr-2" size={28} />
                HackTheRecipe
              </div>
            </div>

            {/* Search Bar + Chat Button */}
            <div className="order-last w-full lg:order-none lg:w-auto lg:flex-1 lg:mx-8 max-w-2xl flex items-center">
              <form onSubmit={handleSearch} className="relative flex-1">
                <Input
                  type="text"
                  value={localSearchQuery}
                  onChange={handleInputChange}
                  placeholder="Search for products, brands and more..."
                  className="w-full pl-10 pr-4 bg-gray-50 border-gray-300 focus:border-brand-blue focus:ring-2 focus:ring-brand-blue focus:ring-opacity-20"
                  ref={searchInputRef}
                />
                <Search
                  className="absolute left-3 top-3 text-gray-400"
                  size={16}
                />
              </form>

              <Button
                type="button"
                variant="outline"
                className="ml-2 px-4 py-2 h-10 bg-brand-blue text-white hover:bg-brand-dark-blue border-brand-blue flex items-center space-x-2"
                onClick={toggleChat}
                ref={chatButtonRef}
                aria-label="Open Recipe Master"
              >
                <ChefHat size={16} />
                <span className="hidden sm:inline text-sm font-medium">Recipe Master</span>
              </Button>
            </div>

            {/* User Actions */}
            <div className="flex items-center space-x-1 sm:space-x-4">
              {onReplayDemo && (
                <Button
                  variant="ghost"
                  size="sm"
                  className="text-gray-600 hover:text-brand-blue"
                  onClick={onReplayDemo}
                  aria-label="Replay demo"
                >
                  <Sparkles size={18} className="sm:mr-1" />
                  <span className="hidden sm:inline">Demo</span>
                </Button>
              )}
              <Button
                variant="ghost"
                size="sm"
                className="text-gray-600 hover:text-brand-blue"
              >
                <User size={20} />
              </Button>
              <Button
                variant="ghost"
                size="sm"
                className="text-gray-600 hover:text-brand-blue relative"
                onClick={onCartClick}
                ref={cartButtonRef}
              >
                <ShoppingCart size={20} />
                {cartCount > 0 && (
                  <span className="absolute -top-2 -right-2 bg-brand-yellow text-brand-dark-blue text-xs rounded-full h-5 w-5 flex items-center justify-center font-medium">
                    {cartCount > 99 ? "99+" : cartCount}
                  </span>
                )}
              </Button>
            </div>
          </div>
        </div>
      </header>

      {isChatOpen && (
        <ChatWindow
          onClose={closeChat}
          addToCart={addToCart}
          demoMessage={demoChatMessage}
          demoAutoSend={demoChatAutoSend}
          demoAutoAddFirst={demoChatAutoAddFirst}
        />
      )}
    </>
  );
}
