import { Product } from "../../types/product";
import { Badge } from "../ui/Badge";
import { formatStock, formatMoney } from "../../utils/formatters";
import { ProductThumb } from "./ProductThumb";

interface ProductTableProps {
  products: Product[];
  onAdjustStock: (productId: number, quantity: number) => void;
  onClearance?: (product: Product) => void;
  onEdit?: (product: Product) => void;
}

export function ProductTable({ products, onAdjustStock, onClearance, onEdit }: ProductTableProps) {
  if (products.length === 0) {
    return <p className="px-4 py-8 text-center text-sm text-slate-600">No products found.</p>;
  }

  return (
    <div className="hidden overflow-x-auto md:block">
      <table className="w-full min-w-[760px] text-left text-sm">
        <thead className="border-b border-slate-200 text-slate-600">
          <tr>
            <th className="px-4 py-3 font-medium">Name</th>
            <th className="px-4 py-3 font-medium">Category</th>
            <th className="px-4 py-3 font-medium">Stock</th>
            <th className="px-4 py-3 font-medium">SKU</th>
            <th className="px-4 py-3 font-medium">Price</th>
            {onClearance && <th className="px-4 py-3 font-medium">Status</th>}
            {onEdit && <th className="px-4 py-3 font-medium">Actions</th>}
          </tr>
        </thead>
        <tbody>
          {products.map((product) => (
            <tr key={product.id} className="border-b border-slate-100">
              <td className="px-4 py-3 font-medium">
                <div className="flex items-center gap-3">
                  <ProductThumb src={product.imageUrl} name={product.name} />
                  <span>{product.name}</span>
                </div>
              </td>
              <td className="px-4 py-3">{product.category}</td>
              <td
                className={`px-4 py-3 ${product.stock <= product.lowStockThreshold ? "text-amber-700" : ""}`}
              >
                {formatStock(product.stock)} {product.unit}
              </td>
              <td className="px-4 py-3">{product.sku || "-"}</td>
              <td className="px-4 py-3">
                {product.isClearance && product.clearancePrice ? (
                  <span>
                    <span className="text-red-600 font-medium">Rs {formatMoney(product.clearancePrice)}</span>
                    <span className="ml-1 text-xs text-slate-400 line-through">Rs {formatMoney(product.sellingPrice)}</span>
                  </span>
                ) : (
                  <>Rs {formatMoney(product.sellingPrice)}</>
                )}
              </td>
              {onClearance && (
                <td className="px-4 py-3">
                  {product.isClearance ? (
                    <button
                      onClick={() => onClearance(product)}
                      className="rounded-full bg-red-100 px-2.5 py-0.5 text-xs font-medium text-red-700 hover:bg-red-200"
                      type="button"
                    >
                      Clearance
                    </button>
                  ) : (
                    <button
                      onClick={() => onClearance(product)}
                      className="rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-medium text-slate-500 hover:bg-teal-100 hover:text-teal-700"
                      type="button"
                    >
                      Set Clearance
                    </button>
                  )}
                </td>
              )}
              {onEdit && (
                <td className="px-4 py-3">
                  <button
                    onClick={() => onEdit(product)}
                    className="rounded-md border border-slate-300 px-2.5 py-1 text-xs font-medium text-slate-600 hover:bg-slate-100 hover:text-teal-700"
                    type="button"
                  >
                    Edit
                  </button>
                </td>
              )}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
