import { Product } from "../../types/product";
import { Badge } from "../ui/Badge";
import { formatStock, formatMoney } from "../../utils/formatters";

interface ProductTableProps {
  products: Product[];
  onAdjustStock: (productId: number, quantity: number) => void;
}

export function ProductTable({ products, onAdjustStock }: ProductTableProps) {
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
          </tr>
        </thead>
        <tbody>
          {products.map((product) => (
            <tr key={product.id} className="border-b border-slate-100">
              <td className="px-4 py-3 font-medium">{product.name}</td>
              <td className="px-4 py-3">{product.category}</td>
              <td
                className={`px-4 py-3 ${product.stock <= product.lowStockThreshold ? "text-amber-700" : ""}`}
              >
                {formatStock(product.stock)} {product.unit}
              </td>
              <td className="px-4 py-3">{product.sku || "-"}</td>
              <td className="px-4 py-3">Rs {formatMoney(product.sellingPrice)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
