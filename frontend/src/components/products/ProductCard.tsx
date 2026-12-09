import { Product } from "../../types/product";
import { Badge } from "../ui/Badge";
import { formatStock, formatMoney } from "../../utils/formatters";
import { ProductThumb } from "./ProductThumb";

interface ProductCardProps {
  product: Product;
  onAdjustStock: (productId: number, quantity: number) => void;
  onEdit?: (product: Product) => void;
}

export function ProductCard({ product, onAdjustStock, onEdit }: ProductCardProps) {
  const isLowStock = product.stock <= product.lowStockThreshold;

  return (
    <article className="px-4 py-4">
      <div className="flex items-start justify-between gap-3">
        <div className="flex min-w-0 items-center gap-3">
          <ProductThumb src={product.imageUrl} name={product.name} className="h-12 w-12" />
          <div className="min-w-0">
            <p className="truncate font-medium">{product.name}</p>
            <p className="mt-1 text-sm text-slate-600">{product.category}</p>
          </div>
        </div>
        <div className="flex shrink-0 items-center gap-2">
          {onEdit && (
            <button
              onClick={() => onEdit(product)}
              className="rounded-md border border-slate-300 px-2 py-0.5 text-xs font-medium text-slate-600 hover:bg-slate-100 hover:text-teal-700"
              type="button"
            >
              Edit
            </button>
          )}
          <Badge variant={product.productType === "loose" ? "default" : "success"}>
            {product.productType}
          </Badge>
        </div>
      </div>

      <div className="mt-4 grid grid-cols-2 gap-3 text-sm">
        <Stat label="Stock" value={`${formatStock(product.stock)} ${product.unit}`} />
        <Stat label="Price" value={`Rs ${formatMoney(product.sellingPrice)}`} />
      </div>

      {isLowStock && (
        <div className="mt-3 flex items-center gap-2 rounded-md bg-amber-50 px-3 py-2 text-sm text-amber-900">
          <svg className="h-4 w-4 shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
            <path strokeLinecap="round" strokeLinejoin="round" d="M12 9v2m0 4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
          </svg>
          Low stock
        </div>
      )}

      <div className="mt-4 grid grid-cols-2 gap-2">
        <button
          className="inline-flex h-11 items-center justify-center gap-2 rounded-md border border-slate-300 text-sm font-medium hover:bg-slate-100"
          onClick={() => onAdjustStock(product.id, -1)}
          type="button"
        >
          <svg className="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
            <path strokeLinecap="round" strokeLinejoin="round" d="M20 12H4" />
          </svg>
          Stock
        </button>
        <button
          className="inline-flex h-11 items-center justify-center gap-2 rounded-md bg-teal-700 text-sm font-medium text-white hover:bg-teal-800"
          onClick={() => onAdjustStock(product.id, 1)}
          type="button"
        >
          <svg className="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
            <path strokeLinecap="round" strokeLinejoin="round" d="M12 4v16m8-8H4" />
          </svg>
          Stock
        </button>
      </div>
    </article>
  );
}

function Stat({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-md bg-slate-50 p-3">
      <p className="text-xs uppercase tracking-normal text-slate-500">{label}</p>
      <p className="mt-1 break-words font-medium">{value}</p>
    </div>
  );
}
